# -*- coding: utf-8 -*-
"""Postes de toutes marques : catalogue des modeles et lecture CAT par famille.

Familles :
  kenwood   Kenwood, Elecraft, FlexRadio (SmartSDR CAT)   -> cat.CatPoller (texte « IF; SM; »)
  yaesu     Yaesu recents (FTDX10/101, FT-991A, FT-710...) -> texte « FA; MD0; SM0; TX; »
  yaesu_old Yaesu FT-817/818/857/897                       -> binaire 5 octets
  civ       Icom et Xiegu                                  -> CI-V (FE FE ... FD)
  hamlib    tout autre poste via rigctld (Hamlib)          -> TCP, port 4532
  flrig     tout autre poste via flrig                     -> XML-RPC, port 12345
"""
import socket
import threading
import time
import xmlrpc.client

from . import cat

ELECRAFT_MODES = dict(cat.KENWOOD_MODES, **{"6": "DATA", "9": "DATA-R"})

# Methode directe (protocole ecrit et teste dans LiveCam), par (marque, modele Hamlib).
# Tous les autres postes de la liste Hamlib passent par rigctld, lance automatiquement.
_KW = lambda sm, s9, mx, baud, **k: dict(proto="kenwood", sm_cmd=sm, s9=s9, max=mx, baud=baud, **k)
_YA = lambda baud=38400: dict(proto="yaesu", s9=130, max=255, baud=baud)
_YO = dict(proto="yaesu_old", s9=9, max=15, baud=4800)
_CI = lambda addr, baud=19200: dict(proto="civ", civ=addr, s9=120, max=241, baud=baud)
NATIVE = {
    # 0.7.3 : TS-990S : pas d'état émission dans IF (P8 toujours 0) : émission par Auto Information (AI2)
    ("Kenwood", "TS-990S"): _KW("SM0;", 35, 70, 115200, tx_ai=True, md_cmd="MD0;"), ("Kenwood", "TS-890S"): _KW("SM;", 35, 70, 115200),
    ("Kenwood", "TS-590S"): _KW("SM0;", 15, 30, 115200), ("Kenwood", "TS-590SG"): _KW("SM0;", 15, 30, 115200),
    ("Kenwood", "TS-2000"): _KW("SM0;", 15, 30, 57600), ("Kenwood", "TS-480"): _KW("SM0;", 15, 30, 57600),
    ("Kenwood", "TS-870S"): _KW("SM;", 15, 30, 57600),
    ("Elecraft", "K3"): _KW("SM;", 9, 15, 38400, modes=ELECRAFT_MODES),
    ("Elecraft", "K3S"): _KW("SM;", 9, 15, 38400, modes=ELECRAFT_MODES),
    ("Elecraft", "K4"): _KW("SM;", 9, 15, 115200, modes=ELECRAFT_MODES),
    ("Elecraft", "KX2"): _KW("SM;", 9, 15, 38400, modes=ELECRAFT_MODES),
    ("Elecraft", "KX3"): _KW("SM;", 9, 15, 38400, modes=ELECRAFT_MODES),
    ("FlexRadio", "6xxx"): _KW("SM0;", 15, 30, 115200),
    ("Yaesu", "FTDX-101D"): _YA(), ("Yaesu", "FTDX-101MP"): _YA(), ("Yaesu", "FTDX-10"): _YA(),
    ("Yaesu", "FT-710"): _YA(), ("Yaesu", "FT-991"): _YA(), ("Yaesu", "FT-891"): _YA(),
    ("Yaesu", "FTDX-3000"): _YA(), ("Yaesu", "FTDX-5000"): _YA(),
    ("Yaesu", "FT-817"): _YO, ("Yaesu", "FT-818"): _YO, ("Yaesu", "FT-857"): _YO,
    ("Yaesu", "FT-897"): _YO, ("Yaesu", "FT-897D"): _YO,
    ("Icom", "IC-7300"): _CI(0x94), ("Icom", "IC-7610"): _CI(0x98), ("Icom", "IC-705"): _CI(0xA4),
    ("Icom", "IC-905"): _CI(0xAC), ("Icom", "IC-9700"): _CI(0xA2), ("Icom", "IC-7850/7851"): _CI(0x8E),
    ("Icom", "IC-7800"): _CI(0x6A), ("Icom", "IC-7700"): _CI(0x74), ("Icom", "IC-7600"): _CI(0x7A),
    ("Icom", "IC-7410"): _CI(0x80), ("Icom", "IC-9100"): _CI(0x7C), ("Icom", "IC-7100"): _CI(0x88),
    ("Icom", "IC-7000"): _CI(0x70), ("Icom", "IC-756PROIII"): _CI(0x6E), ("Icom", "IC-746PRO"): _CI(0x66, 9600),
    ("Icom", "IC-718"): _CI(0x5E, 9600), ("Icom", "IC-R8600"): _CI(0x96),
    ("Xiegu", "G90"): _CI(0x88), ("Xiegu", "X6100"): _CI(0x70), ("Xiegu", "X5105"): _CI(0x70),
}

# Serveurs deja lances par l'utilisateur (rigctld ou flrig)
SERVERS_BRAND = "Autres (serveur déjà lancé)"
SERVERS = {
    "Hamlib rigctld (déjà lancé)": {"proto": "hamlib", "host": "127.0.0.1", "tcp": 4532, "s9": 54, "max": 114},
    "flrig": {"proto": "flrig", "host": "127.0.0.1", "tcp": 12345, "s9": 50, "max": 100},
}

# Liste complete des postes : celle de Hamlib (la meme que TxPix)
from .riglist import HAMLIB_VERSION, RIGS
HAMLIB = {(brand, model): (num, state) for num, brand, model, state in RIGS}
CATALOG = {}
for _num, _brand, _model, _state in sorted(RIGS, key=lambda r: (r[1].lower(), r[2].lower())):
    CATALOG.setdefault(_brand, {})[_model] = _state
CATALOG = dict(sorted(CATALOG.items(), key=lambda kv: kv[0].lower()))
CATALOG[SERVERS_BRAND] = {m: "Stable" for m in SERVERS}

# Noms utilises par les versions 0.1.16 et avant -> noms Hamlib
OLD_NAMES = {
    "TS-890": ("Kenwood", "TS-890S"), "TS-590S / TS-590SG": ("Kenwood", "TS-590SG"),
    "TS-870": ("Kenwood", "TS-870S"), "K3 / K3S": ("Elecraft", "K3"), "KX2 / KX3": ("Elecraft", "KX3"),
    "Flex 6000 / 8000 (SmartSDR CAT)": ("FlexRadio", "6xxx"), "FTDX101D / FTDX101MP": ("Yaesu", "FTDX-101D"),
    "FTDX10": ("Yaesu", "FTDX-10"), "FT-991 / FT-991A": ("Yaesu", "FT-991"), "FTDX3000": ("Yaesu", "FTDX-3000"),
    "FTDX5000": ("Yaesu", "FTDX-5000"), "FT-817 / FT-818": ("Yaesu", "FT-817"), "IC-7851": ("Icom", "IC-7850/7851"),
    "IC-7850": ("Icom", "IC-7850/7851"), "Autre Icom (adresse CI-V à régler)": ("Icom", "IC-7300"),
    "Hamlib (rigctld)": (SERVERS_BRAND, "Hamlib rigctld (déjà lancé)"), "flrig": (SERVERS_BRAND, "flrig"),
}

SERIAL_PROTOS = ("kenwood", "yaesu", "yaesu_old", "civ", "hamlib_auto")


def find_model(brand, model, force_hamlib=False):
    """(marque, modele, reglages). Reglages : methode directe si elle existe, sinon Hamlib automatique."""
    if model in OLD_NAMES and (brand, model) not in HAMLIB:
        brand, model = OLD_NAMES[model]
    if brand == SERVERS_BRAND and model in SERVERS:
        return brand, model, SERVERS[model]
    if (brand, model) not in HAMLIB:                       # marque absente (ancien fichier) : on cherche
        hits = [k for k in HAMLIB if k[1] == model]
        brand, model = hits[0] if hits else ("Kenwood", "TS-890S")
    num, state = HAMLIB[(brand, model)]
    native = NATIVE.get((brand, model))
    if native and not force_hamlib:
        return brand, model, dict(native, hamlib=num, state=state)
    return brand, model, {"proto": "hamlib_auto", "hamlib": num, "state": state,
                          "baud": (native or {}).get("baud", 38400), "s9": 54, "max": 114}


# ============================================================================ base
class RigPoller(threading.Thread):
    """Base commune : connexion, reconnexion, etat en ligne / hors ligne."""

    def __init__(self, rig_cfg, state, journal, stop_event, poll_ms, debug=False):
        super().__init__(daemon=True)
        self.cfg, self.state, self.journal = rig_cfg, state, journal
        self.stop_event = stop_event
        self.poll = max(50, int(poll_ms)) / 1000.0
        self.debug = debug
        _, _, self.info = find_model(rig_cfg.get("brand"), rig_cfg.get("model"), rig_cfg.get("force_hamlib"))
        self.host = rig_cfg.get("host") or self.info.get("host", "127.0.0.1")
        self.tcp = int(rig_cfg.get("tcp") or self.info.get("tcp", 0) or 0)
        self.pw = cat.PowerTimer(rig_cfg.get("power_auto", True))       # 0.13.0 : puissance d'émission
        self.power_max = float(rig_cfg.get("power_max") or 100)

    def read_power(self):
        """Puissance réglée sur le poste, en W (None = le poste ne la donne pas)."""
        return None

    def poll_power(self):
        if self.pw.due():
            try:
                w = self.read_power()
            except Exception:
                w = None
            self.pw.done(w is not None)
            if w is not None:
                self.state.update(power=w)

    def log(self, msg):
        self.journal.write("%s : %s" % (self.cfg["label"], msg))

    def where(self):
        return self.cfg["port"]

    def connect(self):
        raise NotImplementedError

    def close(self):
        pass

    def read_rig(self):
        """Interroge le poste. Renvoie True si le poste a repondu."""
        raise NotImplementedError

    def run(self):
        last_error = None
        while not self.stop_event.is_set():
            try:
                self.connect()
                self.log(tr("connecté (%s)") % self.where())
                last_error = None
                silent = 0
                while not self.stop_event.is_set():
                    if self.read_rig():
                        self.poll_power()
                        if silent >= 5 or not self.state.connected:
                            self.log(tr("poste en ligne"))
                        silent = 0
                        self.state.set_connected(True)
                    else:
                        silent += 1
                        if silent == 5:
                            self.log(tr("aucune réponse du poste (éteint ? mauvaise vitesse ? mauvaise adresse ?)"))
                            self.state.set_connected(False)
                    self.stop_event.wait(self.poll)
            except Exception as e:
                self.state.set_connected(False)
                if str(e) != last_error:
                    self.log(tr("%s indisponible (%s) - nouvel essai toutes les 3 s") % (self.where(), e))
                    last_error = str(e)
            finally:
                try:
                    self.close()
                except Exception:
                    pass
            self.stop_event.wait(3)
        self.state.set_connected(False)


class SerialPoller(RigPoller):
    def connect(self):
        if cat.serial is None:
            raise RuntimeError(tr("module pyserial absent"))
        self.ser = cat.serial.Serial(self.cfg["port"], int(self.cfg["baud"]), timeout=0.1, write_timeout=1,
                                     rtscts=bool(self.cfg.get("rtscts")))
        self.buf = b""

    def close(self):
        if getattr(self, "ser", None):
            self.ser.close()
            self.ser = None


# ============================================================================ Yaesu recents
YAESU_MODES = {"1": "LSB", "2": "USB", "3": "CW", "4": "FM", "5": "AM", "6": "RTTY-L", "7": "CW-R",
               "8": "DATA-L", "9": "RTTY-U", "A": "DATA-FM", "B": "FM-N", "C": "DATA-U", "D": "AM-N",
               "E": "PSK", "F": "DATA-FM-N"}


class YaesuPoller(SerialPoller):
    """Yaesu recents : commandes texte FA; MD0; SM0; TX;"""

    def query(self, cmd, prefix):
        self.ser.write(cmd.encode("ascii"))
        deadline = time.time() + 0.5
        while time.time() < deadline:
            chunk = self.ser.read(self.ser.in_waiting or 1)
            if chunk:
                self.buf += chunk
            while b";" in self.buf:
                frame, self.buf = self.buf.split(b";", 1)
                text = frame.decode("ascii", "replace").strip()
                if self.debug and text:
                    self.log("<- %s;" % text)
                if text.startswith(prefix):
                    return text[len(prefix):]
        return None

    def read_rig(self):
        fa = self.query("FA;", "FA")
        if fa is None or not fa.isdigit():
            return False
        md = self.query("MD0;", "MD0")
        sm = self.query("SM0;", "SM0")
        tx = self.query("TX;", "TX")
        self.state.update(freq=int(fa),
                          mode=YAESU_MODES.get(md[:1], "?") if md else None,
                          raw=int(sm[-3:]) if sm and sm[-3:].isdigit() else None,
                          tx=(tx[:1] in ("1", "2")) if tx else None)
        return True

    def read_power(self):
        pc = self.query("PC;", "PC")                # « PC100 » (FTDX101 : « PC1100 ») : 3 derniers chiffres
        return int(pc[-3:]) if pc and pc[-3:].isdigit() else None


# ============================================================================ Yaesu FT-817/857/897
YAESU_OLD_MODES = {0x00: "LSB", 0x01: "USB", 0x02: "CW", 0x03: "CW-R", 0x04: "AM", 0x06: "WFM",
                   0x08: "FM", 0x0A: "DIG", 0x0C: "PKT", 0x88: "FM-N"}


class YaesuOldPoller(SerialPoller):
    """FT-817/818/857/897 : commandes binaires de 5 octets."""

    def cmd(self, op, n):
        self.ser.reset_input_buffer()
        self.ser.write(bytes([0, 0, 0, 0, op]))
        data = b""
        deadline = time.time() + 0.5
        while len(data) < n and time.time() < deadline:
            data += self.ser.read(n - len(data))
        if self.debug:
            self.log("<- %s" % data.hex(" "))
        return data if len(data) == n else None

    def read_rig(self):
        fm = self.cmd(0x03, 5)                     # frequence (BCD, pas de 10 Hz) + mode
        if not fm:
            return False
        freq = int(fm[:4].hex()) * 10 if fm[:4].hex().isdigit() else None
        rx = self.cmd(0xE7, 1)                     # etat reception : S-metre sur 4 bits
        txs = self.cmd(0xF7, 1)                    # etat emission : bit 7 = 0 pendant l'emission
        self.state.update(freq=freq, mode=YAESU_OLD_MODES.get(fm[4], "?"),
                          raw=(rx[0] & 0x0F) if rx else None,
                          tx=(not (txs[0] & 0x80)) if txs else None)
        return True


# ============================================================================ Icom / Xiegu (CI-V)
CIV_MODES = {0x00: "LSB", 0x01: "USB", 0x02: "AM", 0x03: "CW", 0x04: "RTTY", 0x05: "FM", 0x06: "WFM",
             0x07: "CW-R", 0x08: "RTTY-R", 0x17: "DV"}
CTRL = 0xE0          # adresse du programme sur le bus CI-V


def bcd_le(data):
    """Frequence CI-V : 5 octets BCD, chiffres de poids faible en premier."""
    f = 0
    for i, b in enumerate(data):
        f += ((b >> 4) * 10 + (b & 0x0F)) * (100 ** i)
    return f


class CivPoller(SerialPoller):
    def where(self):
        return tr("%s, adresse CI-V %02Xh") % (self.cfg["port"], self.addr())

    def addr(self):
        a = self.cfg.get("civ")
        if a is None or a == "":
            a = self.info.get("civ", 0x94)
        return int(a, 16) if isinstance(a, str) else int(a)

    def frames(self):
        """Lit les trames FE FE .. FD destinees au programme (les echos sont ignores)."""
        out = []
        chunk = self.ser.read(self.ser.in_waiting or 1)
        if chunk:
            self.buf += chunk
        while True:
            start = self.buf.find(b"\xfe\xfe")
            if start < 0:
                self.buf = self.buf[-1:]
                break
            end = self.buf.find(b"\xfd", start)
            if end < 0:
                self.buf = self.buf[start:]
                break
            fr = self.buf[start + 2:end]
            self.buf = self.buf[end + 1:]
            if self.debug:
                self.log("<- FE FE %s FD" % fr.hex(" "))
            if len(fr) >= 3 and fr[0] in (CTRL, 0x00) and fr[1] == self.addr():
                out.append(fr[2:])
        return out

    def ask(self, cmd, sub=b""):
        self.ser.write(b"\xfe\xfe" + bytes([self.addr(), CTRL, cmd]) + sub + b"\xfd")
        deadline = time.time() + 0.4
        while time.time() < deadline:
            for fr in self.frames():
                self.handle(fr)
                if fr[0] == cmd and fr[1:1 + len(sub)] == sub:
                    return fr[1 + len(sub):]
                if fr[0] == 0xFA:                 # « NG » : commande non geree par ce poste
                    return None
        return None

    def handle(self, fr):
        """Trames spontanees (mode « transceive ») : frequence ou mode change sur le poste."""
        if fr[0] in (0x00, 0x03) and len(fr) >= 6:
            self.state.update(freq=bcd_le(fr[1:6]))
        elif fr[0] in (0x01, 0x04) and len(fr) >= 2:
            self.state.update(mode=CIV_MODES.get(fr[1], "?"))

    def read_rig(self):
        f = self.ask(0x03)
        if f is None or len(f) < 5:
            return False
        self.state.update(freq=bcd_le(f[:5]))
        m = self.ask(0x04)
        if m:
            self.state.update(mode=CIV_MODES.get(m[0], "?"))
        s = self.ask(0x15, b"\x02")
        if s and len(s) >= 2:
            self.state.update(raw=int(s[:2].hex()) if s[:2].hex().isdigit() else None)
        t = self.ask(0x1C, b"\x00")
        if t:
            self.state.update(tx=(t[0] == 0x01))
        return True

    def read_power(self):
        """14 0A : réglage RF POWER de 0000 à 0255 (BCD) -> W selon la puissance max du poste."""
        p = self.ask(0x14, b"\x0a")
        if not p or len(p) < 2 or not p[:2].hex().isdigit():
            return None
        return round(min(255, int(p[:2].hex())) / 255.0 * self.power_max, 1)


# ============================================================================ Hamlib (rigctld)
class HamlibPoller(RigPoller):
    def where(self):
        return "rigctld %s:%s" % (self.host, self.tcp)

    def connect(self):
        self.sock = socket.create_connection((self.host, self.tcp), timeout=2)
        self.rf = self.sock.makefile("r", encoding="ascii", errors="replace")

    def close(self):
        if getattr(self, "sock", None):
            self.sock.close()
            self.sock = None

    def ask(self, cmd, lines=1):
        self.sock.sendall((cmd + "\n").encode("ascii"))
        out = [self.rf.readline().strip() for _ in range(lines)]
        if self.debug:
            self.log("%s -> %s" % (cmd, out))
        return out

    def read_rig(self):
        f = self.ask("f")[0]
        if not f.lstrip("-").isdigit():
            return False
        mode = self.ask("m", 2)[0]
        strength = self.ask("l STRENGTH")[0]          # dB par rapport a S9 (S0 = -54)
        ptt = self.ask("t")[0]
        raw = int(strength) + 54 if strength.lstrip("-").isdigit() else None
        self.state.update(freq=int(f), mode=mode or "?", raw=max(0, raw) if raw is not None else None,
                          tx=(ptt == "1") if ptt in ("0", "1") else None)
        return True

    def read_power(self):
        """l RFPOWER : réglage de 0.0 à 1.0 -> W selon la puissance max du poste."""
        v = self.ask("l RFPOWER")[0]
        try:
            f = float(v)
        except ValueError:
            return None
        return round(max(0.0, min(1.0, f)) * self.power_max, 1) if not v.startswith("RPRT") else None


# ============================================================================ Hamlib automatique
import atexit
import glob
import os
import shutil
import subprocess
import sys
from .i18n import tr

_CHILDREN = []
atexit.register(lambda: [p.kill() for p in _CHILDREN if p.poll() is None])


def find_rigctld(custom=""):
    """rigctld.exe : chemin choisi, a cote du programme, dans le PATH, ou installation Hamlib."""
    from .config import app_dir
    exe = "rigctld.exe" if sys.platform == "win32" else "rigctld"
    cands = [custom] if custom else []
    for base in (app_dir(), getattr(sys, "_MEIPASS", "")):
        if base:
            cands += [os.path.join(base, exe), os.path.join(base, "hamlib", exe), os.path.join(base, "hamlib", "bin", exe)]
    w = shutil.which("rigctld")
    if w:
        cands.append(w)
    if sys.platform == "win32":
        for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            if pf:
                cands += sorted(glob.glob(os.path.join(pf, "hamlib-w64-*", "bin", exe)), reverse=True)
                cands += sorted(glob.glob(os.path.join(pf, "hamlib-w32-*", "bin", exe)), reverse=True)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


class HamlibAutoPoller(HamlibPoller):
    """Lance rigctld avec le numero de modele Hamlib, puis le lit comme HamlibPoller."""
    rigctld_path = ""          # chemin choisi dans les reglages (optionnel)

    def where(self):
        return tr("Hamlib n° %s sur %s") % (self.info["hamlib"], self.cfg["port"])

    def connect(self):
        exe = find_rigctld(self.rigctld_path)
        if not exe:
            raise RuntimeError(tr("rigctld.exe (Hamlib) introuvable : relancez build_exe.bat, "
                               "ou indiquez son chemin dans Réglages > Postes"))
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        self.host, self.tcp = "127.0.0.1", s.getsockname()[1]
        s.close()
        cmd = [exe, "-m", str(self.info["hamlib"]), "-r", self.cfg["port"], "-s", str(int(self.cfg["baud"])),
               "-T", "127.0.0.1", "-t", str(self.tcp)]
        if self.cfg.get("rtscts"):
            cmd += ["-C", "serial_handshake=Hardware"]
        flags = 0x08000000 if sys.platform == "win32" else 0
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=flags)
        _CHILDREN.append(self.proc)
        deadline = time.time() + 8
        while time.time() < deadline:
            if self.proc.poll() is not None:
                err = self.proc.stderr.read().decode("utf-8", "replace").strip().splitlines()
                raise RuntimeError(tr("rigctld s'est arrêté : %s") % (err[-1] if err else "?"))
            try:
                HamlibPoller.connect(self)
                return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError(tr("rigctld ne répond pas"))

    def close(self):
        HamlibPoller.close(self)
        p = getattr(self, "proc", None)
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()
        self.proc = None


# ============================================================================ flrig
class FlrigPoller(RigPoller):
    def where(self):
        return "flrig %s:%s" % (self.host, self.tcp)

    def connect(self):
        url = "http://%s:%s/RPC2" % (self.host, self.tcp)
        self.rpc = xmlrpc.client.ServerProxy(url, allow_none=True)
        self.rpc.main.get_version()

    def read_rig(self):
        try:
            freq = int(float(self.rpc.rig.get_vfo()))
        except Exception:
            return False
        try:
            mode = str(self.rpc.rig.get_mode())
        except Exception:
            mode = None
        try:
            raw = int(float(self.rpc.rig.get_smeter()))
        except Exception:
            raw = None
        try:
            tx = bool(int(self.rpc.rig.get_ptt()))
        except Exception:
            tx = None
        self.state.update(freq=freq, mode=mode, raw=raw, tx=tx)
        return True

    def read_power(self):
        return float(self.rpc.rig.get_power())


def make_poller(rig_cfg, state, journal, stop_event, poll_ms, debug=False):
    _, _, info = find_model(rig_cfg.get("brand"), rig_cfg.get("model"), rig_cfg.get("force_hamlib"))
    proto = info["proto"]
    if proto == "kenwood":
        return cat.CatPoller(rig_cfg, state, journal, stop_event, poll_ms, debug)
    cls = {"yaesu": YaesuPoller, "yaesu_old": YaesuOldPoller, "civ": CivPoller,
           "hamlib": HamlibPoller, "hamlib_auto": HamlibAutoPoller, "flrig": FlrigPoller}[proto]
    return cls(rig_cfg, state, journal, stop_event, poll_ms, debug)
