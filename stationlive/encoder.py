# -*- coding: utf-8 -*-
"""Encodage et envoi vers Twitch avec FFmpeg, reconnexion automatique."""
import glob
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

from .config import app_dir
from .cadence import FrameQueue
from .i18n import tr

STALL = 15          # 0.23.0 : secondes sans image envoyee avant de refaire la connexion
HW_ENCODERS = ["h264_nvenc", "h264_amf", "h264_qsv"]
ENCODER_NAMES = {
    "libx264": tr("x264 (processeur)"),
    "h264_nvenc": "NVENC (NVIDIA)",
    "h264_amf": "AMF (AMD)",
    "h264_qsv": "QuickSync (Intel)",
}
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

RE_STATS = re.compile(r"frame=\s*(\d+).*?fps=\s*([\d.]+).*?bitrate=\s*(?:([\d.]+)\s*kbits/s|N/A).*?speed=\s*([\d.]+|N/A)")
RE_DUPDROP = re.compile(r"dup=\s*(\d+)\s+drop=\s*(\d+)")


def find_ffmpeg():
    """Cherche ffmpeg : a cote du programme, dans le PATH, puis la ou winget et les
    installations manuelles habituelles le mettent (pas besoin de redemarrer la session)."""
    exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for folder in (app_dir(), getattr(sys, "_MEIPASS", ""), os.getcwd()):
        path = os.path.join(folder, exe)
        if folder and os.path.isfile(path):
            return path
    found = shutil.which("ffmpeg")
    if found:
        return found
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA", "")
        candidates = [os.path.join(local, "Microsoft", "WinGet", "Links", exe)]
        candidates += sorted(glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages",
                                                    "Gyan.FFmpeg*", "*", "bin", exe)), reverse=True)
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), "C:\\"):
            candidates += [os.path.join(base, "ffmpeg", "bin", exe)]
        for path in candidates:
            if os.path.isfile(path):
                return path
    return None


def ffmpeg_version(ffmpeg):
    """Numero de version principal (6, 7, 9...) ; None si inconnu (version de developpement)."""
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-version"], capture_output=True,
                           timeout=10, creationflags=NO_WINDOW)
        m = re.search(r"ffmpeg version n?(\d+)\.", r.stdout.decode("utf-8", "replace"))
        return int(m.group(1)) if m else None
    except Exception:
        return None


# Erreurs de FFmpeg qui ne se regleront pas en reessayant (option refusee, encodeur absent...)
FATAL_PATTERNS = ("Error parsing options", "Unrecognized option", "Option not found",
                  "cannot be applied to", "Unknown encoder", "Error while opening encoder",
                  "Invalid encoder", "No such filter")


def is_fatal(lines):
    return any(p in line for line in lines for p in FATAL_PATTERNS)


def detect_encoders(ffmpeg):
    """Essaie reellement chaque encodeur materiel (un pilote absent le fait echouer)."""
    found = []
    for enc in HW_ENCODERS:
        try:
            r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                                "-i", "color=s=640x360:d=0.3", "-c:v", enc, "-f", "null", "-"],
                               capture_output=True, timeout=20, creationflags=NO_WINDOW)
            if r.returncode == 0:
                found.append(enc)
        except Exception:
            pass
    found.append("libx264")
    return found


def video_args(encoder, bitrate, fps, x264_preset):
    b = "%dk" % bitrate
    gop = str(int(fps) * 2)           # image cle toutes les 2 s (exige par Twitch)
    common = ["-b:v", b, "-maxrate", b, "-bufsize", "%dk" % (bitrate * 2), "-g", gop, "-keyint_min", gop]
    if encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "cbr",
                "-profile:v", "high", "-bf", "2"] + common
    if encoder == "h264_amf":
        return ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cbr", "-profile:v", "high"] + common
    if encoder == "h264_qsv":
        return ["-c:v", "h264_qsv", "-preset", "medium", "-profile:v", "high"] + common
    return ["-c:v", "libx264", "-preset", x264_preset, "-profile:v", "high",
            "-x264-params", "nal-hrd=cbr", "-minrate", b, "-sc_threshold", "0"] + common


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Encoder:
    """Lance FFmpeg, lui envoie les images (stdin) et le son (TCP local), surveille, relance."""

    def __init__(self, ffmpeg, width, height, fps, target, encoder, stream_cfg, journal, version=None):
        self.ffmpeg, self.W, self.H, self.fps = ffmpeg, width, height, fps
        self.version = version
        self.error = None
        self.target = target                 # adresse rtmp://... ou fichier .flv/.mkv (essai)
        self.encoder = encoder
        self.cfg = stream_cfg
        self.journal = journal
        self.frames = FrameQueue()
        self.t_video0 = None
        self.sock = None
        self.sock_lock = threading.Lock()
        self.live = False
        self.proc = None
        self._resume = False
        self._progress = None                # heure de la derniere image envoyee (None : pas encore)
        self.stats = {"state": "arrete", "fps": 0.0, "bitrate": 0.0, "speed": 0.0,
                      "drop": 0, "dup": 0, "since": 0.0, "restarts": 0, "frames": 0}

    # --------------------------------------------------------------- entrees
    def push_video(self, frame):
        self.frames.push(frame)

    def push_audio(self, data):
        with self.sock_lock:
            if self.sock is None:
                return
            try:
                self.sock.sendall(data)
            except OSError:
                self.sock = None

    # --------------------------------------------------------------- pilotage
    def start(self):
        self.live = True
        self.stats["since"] = time.time()
        threading.Thread(target=self._supervise, daemon=True).start()

    def stop(self):
        self.live = False
        self._kill()
        self.stats["state"] = "arrete"

    def resume(self):
        """0.23.0 : refait tout de suite la connexion avec Twitch (bouton « Reprendre le direct »)."""
        self._resume = True
        p = self.proc
        if self.live and p and p.poll() is None:
            p.kill()                         # sans attendre : FFmpeg peut etre bloque sur le reseau

    def _wait(self, proc):
        """Attend la fin de FFmpeg. Quand Internet coupe, il peut rester bloque plusieurs minutes sans
        erreur, alors que plus rien n'arrive sur Twitch : on l'arrete, le direct reprend ensuite."""
        while True:
            try:
                return proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if self.live and self.target.startswith("rtmp") and self._progress is not None \
                        and time.monotonic() - self._progress > STALL:
                    self.journal.write(tr("Plus rien ne part vers Twitch depuis %d s : nouvelle connexion") % STALL)
                    self._resume = True
                    proc.kill()
                    return proc.wait()

    def _kill(self):
        with self.sock_lock:
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None
        p = self.proc
        if p and p.poll() is None:
            try:
                p.stdin.close()
            except Exception:
                pass
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()

    def _command(self, port):
        st = self.cfg
        # -thread_queue_size en entree : accepte jusqu'a FFmpeg 8, refuse par FFmpeg 9
        tq = lambda n: (["-thread_queue_size", str(n)] if self.version and self.version <= 8 else [])
        cmd = [self.ffmpeg, "-hide_banner", "-loglevel", "warning", "-stats", "-stats_period", "1",
               # image : horodatee par son numero (cadence fixe imposee par le programme)
               "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (self.W, self.H),
               "-framerate", str(self.fps)] + tq(512) + ["-i", "pipe:0",
               # son : horodate par le nombre d'echantillons (meme horloge que l'image)
               "-f", "s16le", "-ar", "48000", "-ac", "2"] + tq(2048) + [
               "-i", "tcp://127.0.0.1:%d?listen=1" % port,
               "-map", "0:v", "-map", "1:a",
               "-fps_mode", "cfr", "-r", str(self.fps), "-pix_fmt", "yuv420p"]
        cmd += video_args(self.encoder, int(st["bitrate"]), self.fps, st.get("x264_preset", "veryfast"))
        cmd += ["-c:a", "aac", "-b:a", "%dk" % int(st.get("audio_bitrate", 160)), "-ar", "48000"]
        if self.target == "essai":
            cmd += ["-f", "null", "-"]          # essai a blanc : rien n'est envoye
        elif self.target.startswith("rtmp"):
            cmd += ["-f", "flv", self.target]
        else:
            cmd += ["-y", self.target]
        return cmd

    def preflight(self, timeout=20):
        """Lance FFmpeg avec la meme commande, sortie vers rien.
        Reussi des qu'une seconde d'images est encodee. Renvoie (ok, lignes)."""
        self.live = True
        result = {}

        def run():
            result["r"] = self._run_once()
        t = threading.Thread(target=run, daemon=True)
        t.start()
        deadline = time.time() + timeout
        while time.time() < deadline and t.is_alive():
            if self.stats["frames"] >= self.fps:
                self.live = False
                self._kill()
                t.join(10)
                return True, []
            time.sleep(0.1)
        self.live = False
        if t.is_alive():
            self._kill()
            t.join(10)
            return False, [tr("aucune image encodee en %d s (PC trop lent ?)") % timeout]
        code, lines = result.get("r", (None, []))
        return False, lines or [tr("FFmpeg s'est arrete (code %s)") % code]

    def _supervise(self):
        while self.live:
            self.stats["state"] = "connexion"
            self._resume = False
            code, last_lines = self._run_once()
            if not self.live:
                break
            if is_fatal(last_lines) and not self._resume:
                self.error = "\n".join(last_lines[-4:])
                self.journal.write(tr("Erreur de FFmpeg qui ne se reglera pas en reessayant : direct arrete"))
                self.live = False
                self.stats["state"] = "erreur"
                return
            self.stats["restarts"] += 1
            self.stats["state"] = "reconnexion"
            if self._resume:
                continue
            self.journal.write(tr("Diffusion interrompue (code %s) : %s") % (code, " | ".join(last_lines[-3:]) or "?"))
            self.journal.write(tr("Nouvelle tentative dans 3 s..."))
            for _ in range(30):
                if not self.live or self._resume:
                    break
                time.sleep(0.1)
        if self.stats["state"] != "erreur":
            self.stats["state"] = "arrete"

    def _run_once(self):
        port = free_port()
        cmd = self._command(port)
        try:
            self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                         stdout=subprocess.DEVNULL, creationflags=NO_WINDOW,
                                         bufsize=0)
        except OSError as e:
            self.journal.write(tr("FFmpeg introuvable ou impossible à lancer : %s") % e)
            self.live = False
            return None, [str(e)]
        proc = self.proc
        lines = []
        self._progress = None
        self.t_video0 = None        # remis a zero AVANT de lancer le fil video (sinon blocage)
        threading.Thread(target=self._read_stderr, args=(proc, lines), daemon=True).start()
        threading.Thread(target=self._write_video, args=(proc,), daemon=True).start()

        # connexion du son au port d'ecoute de FFmpeg
        deadline = time.time() + 15
        while self.live and proc.poll() is None and time.time() < deadline:
            try:
                s = socket.create_connection(("127.0.0.1", port), timeout=1)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                while self.t_video0 is None and proc.poll() is None:
                    time.sleep(0.005)
                with self.sock_lock:
                    # silence = temps ecoule depuis la 1re image : son et image partent du meme zero
                    # + retard reglable : compense la latence de la camera
                    # + une image : l'avance gardee pour que l'image ne saccade pas (0.21.1)
                    lead = int((time.perf_counter() - (self.t_video0 or time.perf_counter())
                                + int(self.cfg.get("audio_delay_ms", 100)) / 1000.0 + 1.0 / self.fps) * 48000)
                    s.sendall(b"\x00" * (lead * 4))
                    self.sock = s
                break
            except OSError:
                time.sleep(0.2)
        code = self._wait(proc)
        with self.sock_lock:
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None
        return code, lines

    def _write_video(self, proc):
        """Envoie exactement fps images par seconde : l'image composee suivante a chaque top
        (la meme une deuxieme fois si la composition est en retard)."""
        self.frames.clear()              # reconnexion : pas de vieilles images
        frame = None
        while frame is None and proc.poll() is None:
            time.sleep(0.01)
            frame = self.frames.pop()
        t0 = time.perf_counter()
        self.t_video0 = t0
        n = 0
        while proc.poll() is None:
            delay = t0 + n / self.fps - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            if frame is None:
                frame = self.frames.pop()
            try:
                proc.stdin.write(frame.tobytes())
            except (OSError, ValueError, AttributeError):
                break
            n += 1
            frame = None

    def _read_stderr(self, proc, lines):
        buf = b""
        while True:
            chunk = proc.stderr.read(4096)
            if not chunk:
                break
            buf += chunk
            parts = re.split(rb"[\r\n]", buf)
            buf = parts.pop()
            for raw in parts:
                line = raw.decode("utf-8", "replace").strip()
                if not line:
                    continue
                m = RE_STATS.search(line)
                if m:
                    if proc is not self.proc:        # derniers mots d'un FFmpeg deja remplace
                        continue
                    n = int(m.group(1))
                    if n > 0 and (self._progress is None or n != self.stats["frames"]):
                        self._progress = time.monotonic()
                    self.stats["state"] = "en direct"
                    self.stats["frames"] = n
                    self.stats["fps"] = float(m.group(2))
                    self.stats["bitrate"] = float(m.group(3)) if m.group(3) else 0.0
                    self.stats["speed"] = 0.0 if m.group(4) == "N/A" else float(m.group(4))
                    d = RE_DUPDROP.search(line)
                    if d:
                        self.stats["dup"], self.stats["drop"] = int(d.group(1)), int(d.group(2))
                    continue
                if line.startswith("frame=") or "Thread message queue blocking" in line \
                        or "Guessed Channel Layout" in line:
                    continue            # messages sans importance
                # ne jamais afficher la cle de stream
                key = self.cfg.get("key")
                if key:
                    line = line.replace(key, "****")
                lines.append(line)
                del lines[:-20]
                self.journal.write("FFmpeg : " + line)
