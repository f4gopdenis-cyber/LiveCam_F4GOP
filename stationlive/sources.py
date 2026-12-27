# -*- coding: utf-8 -*-
"""Sources video : cameras (USB, capture, IP, virtuelles), ecran du PC, mire de test."""
import os
import sys
import threading
import time

import cv2
import numpy as np
from .cadence import FrameQueue
from .i18n import tr

# RTSP en TCP : plus fiable que l'UDP pour les cameras IP
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")


class FrameSource(threading.Thread):
    """Fil qui garde en memoire la derniere image recue."""

    def __init__(self, name, journal):
        super().__init__(daemon=True)
        self.name = name
        self.journal = journal
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.frame = None
        self.stamp = 0.0
        self.ok = False
        self.flow = FrameQueue()             # 0.21.1 : images dans l'ordre pour la composition

    def publish(self, frame):
        with self.lock:
            self.frame = frame
            self.stamp = time.time()
        self.flow.push(frame)
        self.ok = True

    def read(self):
        with self.lock:
            # image trop ancienne = source perdue
            if self.frame is None or time.time() - self.stamp > 3:
                return None
            return self.frame

    def next_frame(self):
        """0.21.1 : image suivante, dans l'ordre (reserve a la composition : une seule lecture par image)."""
        frame = self.flow.pop()
        return frame if self.read() is not None else None

    def stop(self):
        self.stop_event.set()


def fourcc_text(v):
    """Code FOURCC lu sur la camera -> « MJPG », « YUY2 »... (vide si inconnu)."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        return ""
    s = "".join(chr((v >> (8 * i)) & 0xFF) for i in range(4))
    return s if v and s.isprintable() and s.strip() else ""


class CameraSource(FrameSource):
    """Webcam USB, carte de capture, camera virtuelle (numero) ou camera IP (adresse)."""

    LOW = (640, 480, 15)      # 0.8.1 : repli quand la prise USB est saturee

    def __init__(self, cam_cfg, journal):
        super().__init__(cam_cfg["name"], journal)
        self.cfg = cam_cfg
        self.low = False

    def size(self):
        if self.low:
            return self.LOW
        return int(self.cfg["width"]), int(self.cfg["height"]), int(self.cfg["fps"])

    def open(self):
        src = str(self.cfg["source"]).strip()
        if src.startswith("/dev/video") and src[10:].isdigit():
            src = src[10:]                              # /dev/video2 -> camera 2
        if src.isdigit():
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else (
                cv2.CAP_V4L2 if sys.platform.startswith("linux") else cv2.CAP_ANY)
            cap = cv2.VideoCapture(int(src), backend)
            # MJPG : indispensable pour le 720p/1080p a 30 i/s sur la plupart des webcams USB, et
            # plusieurs webcams sur la meme prise USB (format compresse). 0.8.1 : redemande apres la
            # resolution, car avec certaines webcams DirectShow l'oublie en changeant de taille.
            mjpg = cv2.VideoWriter_fourcc(*"MJPG")
            w, h, fps = self.size()
            cap.set(cv2.CAP_PROP_FOURCC, mjpg)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            cap.set(cv2.CAP_PROP_FPS, fps)
            if int(cap.get(cv2.CAP_PROP_FOURCC)) != mjpg:
                cap.set(cv2.CAP_PROP_FOURCC, mjpg)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        else:
            cap = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
        return cap

    def run(self):
        warned = False
        while not self.stop_event.is_set():
            cap = self.open()
            if not cap.isOpened():
                if not warned:
                    self.journal.write(tr("%s : impossible d'ouvrir la source '%s' - nouvel essai toutes les 5 s")
                                       % (self.name, self.cfg["source"]))
                    warned = True
                self.ok = False
                self.stop_event.wait(5)
                continue
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fmt = fourcc_text(cap.get(cv2.CAP_PROP_FOURCC))
            self.journal.write((tr("%s : ouverte (%dx%d)") % (self.name, w, h))
                               + (", %s" % fmt if fmt else ""))
            warned = False
            fails = 0
            got = False
            opened = time.time()
            count, since, told = 0, opened, not str(self.cfg["source"]).strip().isdigit()
            while not self.stop_event.is_set():
                ok, img = cap.read()
                if not ok or img is None:
                    fails += 1
                    if not got and not self.low and w * h > 640 * 480 and time.time() - opened > 5:
                        # ouverte mais aucune image : souvent la prise USB saturee (plusieurs webcams)
                        self.journal.write(tr("%s : aucune image - prise USB saturée ? Caméra passée en "
                                              "640x480 15 i/s (autre prise USB conseillée)") % self.name)
                        self.low = True
                        break
                    if fails > 30 and (got or time.time() - opened > 5):
                        self.journal.write(tr("%s : plus d'image, reconnexion") % self.name)
                        break
                    time.sleep(0.03)
                    continue
                fails = 0
                got = True
                if self.cfg.get("mirror"):
                    img = cv2.flip(img, 1)
                self.publish(img)
                # 0.21.1 : camera plus lente que demande (souvent le manque de lumiere) : on le dit une fois
                count += 1
                now = time.time()
                if now - since >= 10:
                    rate, want = count / (now - since), self.size()[2]
                    if not told and since > opened and rate < want * 0.8:
                        told = True
                        self.journal.write(tr("%s : la caméra n'envoie que %d images/s (%d demandées), l'image peut "
                                              "saccader. Essayez avec plus de lumière.")
                                           % (self.name, round(rate), want))
                    count, since = 0, now
            cap.release()
            self.ok = False
            self.stop_event.wait(1)


class ScreenSource(FrameSource):
    """Capture d'un ecran du PC (ou d'une zone de l'ecran)."""

    def __init__(self, screen_cfg, journal):
        super().__init__(tr("Ecran"), journal)
        self.cfg = screen_cfg

    def run(self):
        try:
            import mss
        except ImportError:
            self.journal.write(tr("Ecran : module mss absent (pip install mss)"))
            return
        period = 1.0 / max(1, int(self.cfg.get("fps", 15)))
        warned = False
        while not self.stop_event.is_set():
            try:
                with mss.mss() as sct:
                    mons = sct.monitors
                    idx = int(self.cfg.get("monitor", 1))
                    if idx < 1 or idx >= len(mons):
                        idx = 1
                    mon = dict(mons[idx])
                    x, y, w, h = [int(v) for v in self.cfg.get("crop", [0, 0, 0, 0])]
                    if w > 0 and h > 0:
                        mon = {"left": mon["left"] + x, "top": mon["top"] + y, "width": w, "height": h}
                    self.journal.write(tr("Ecran : capture %dx%d") % (mon["width"], mon["height"]))
                    warned = False
                    while not self.stop_event.is_set():
                        t = time.perf_counter()
                        img = np.asarray(sct.grab(mon))[:, :, :3]
                        self.publish(np.ascontiguousarray(img))
                        self.stop_event.wait(max(0.0, period - (time.perf_counter() - t)))
            except Exception as e:  # ecran indisponible (session verrouillee, pas d'affichage...)
                self.ok = False
                if not warned:
                    self.journal.write(tr("Ecran : capture impossible (%s) - nouvel essai toutes les 5 s") % e)
                    warned = True
                self.stop_event.wait(5)


class TestSource(FrameSource):
    """Mire de test animee (pour essayer sans camera)."""

    def __init__(self, name, journal, width=1280, height=720, fps=30, hue=0):
        super().__init__(name, journal)
        self.w, self.h, self.fps, self.hue = width, height, fps, hue

    def run(self):
        bars = [(192, 192, 192), (0, 192, 192), (192, 192, 0), (0, 192, 0),
                (192, 0, 192), (0, 0, 192), (192, 0, 0)]
        base = np.zeros((self.h, self.w, 3), np.uint8)
        bw = self.w // len(bars)
        for i, c in enumerate(bars):
            base[:, i * bw:(i + 1) * bw] = c
        if self.hue:
            base = np.roll(base, self.w // 3, axis=1)
        t0 = time.time()
        while not self.stop_event.is_set():
            img = base.copy()
            t = time.time() - t0
            x = int((np.sin(t) * 0.4 + 0.5) * self.w)
            cv2.circle(img, (x, self.h // 2), self.h // 8, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.putText(img, "%s  %s" % (self.name, time.strftime("%H:%M:%S")),
                        (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 4, cv2.LINE_AA)
            self.publish(img)
            self.stop_event.wait(1.0 / self.fps)


def make_camera(cam_cfg, journal):
    src = str(cam_cfg.get("source", "")).strip()
    if not src:
        return None
    if src.lower() == "test":
        return TestSource(cam_cfg["name"], journal)
    return CameraSource(cam_cfg, journal)


def make_screen(screen_cfg, journal):
    if not screen_cfg.get("enabled"):
        return None
    if str(screen_cfg.get("monitor")).lower() == "test":
        return TestSource(tr("Ecran (test)"), journal, 1920, 1080, 15, hue=1)
    return ScreenSource(screen_cfg, journal)
