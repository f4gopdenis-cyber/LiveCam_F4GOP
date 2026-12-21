# -*- coding: utf-8 -*-
"""Capture et mixage du son : son des postes (carte son USB) et micro."""
import collections
import math
import threading
import time

import numpy as np
from .i18n import tr

def _import_sounddevice():
    """Comme TxPix : sous Windows, sounddevice prendrait d'abord un « portaudio.dll » laisse dans le PATH
    par un autre programme radio. On l'en empeche : il utilise le PortAudio fourni avec LiveCam
    (fabrique sans WDM-KS, cause de plantages avec certains pilotes, ex. FlexRadio DAX)."""
    import ctypes.util as cu
    import sys
    fl = cu.find_library
    if sys.platform == "win32":
        cu.find_library = lambda name: None if "portaudio" in str(name).lower() else fl(name)
    try:
        import sounddevice
        return sounddevice
    except Exception:  # PortAudio absent : le programme tourne, en silence
        return None
    finally:
        cu.find_library = fl


sd = _import_sounddevice()

# PortAudio ne supporte pas deux operations en meme temps (ouverture / fermeture / liste) :
# toutes passent par ce verrou, une a la fois.
PA_LOCK = threading.RLock()

RATE = 48000
BLOCK = 960          # 20 ms
MAX_BUFFER = RATE // 5   # au-dela de 200 ms de retard, on rattrape


def _hostapi_index():
    """Sous Windows, DirectSound donne les noms complets et convertit la frequence tout seul."""
    if sd is None:
        return None
    for i, api in enumerate(sd.query_hostapis()):
        if "DirectSound" in api["name"]:
            return i
    return sd.default.hostapi


def list_input_devices():
    if sd is None:
        return []
    with PA_LOCK:
        return _list_input_devices()


def _list_input_devices():
    api = _hostapi_index()
    names = []
    for d in sd.query_devices():
        if d["max_input_channels"] > 0 and (api is None or d["hostapi"] == api):
            if d["name"] not in names:
                names.append(d["name"])
    return names


def _device_index(name):
    api = _hostapi_index()
    for i, d in enumerate(sd.query_devices()):
        if d["name"] == name and d["max_input_channels"] > 0 and (api is None or d["hostapi"] == api):
            return i, d
    return None, None


class Channel:
    def __init__(self, ch_cfg):
        self.cfg = ch_cfg
        self.lock = threading.Lock()
        self.chunks = collections.deque()
        self.count = 0
        self.level_db = -90.0
        self.stream = None
        self.tone = False

    def push(self, data):
        with self.lock:
            self.chunks.append(data)
            self.count += len(data)
            while self.count > MAX_BUFFER:      # derive entre cartes son : on jette le plus ancien
                old = self.chunks.popleft()
                self.count -= len(old)

    def pull(self, n):
        out = np.zeros((n, 2), np.float32)
        with self.lock:
            got = 0
            while got < n and self.chunks:
                c = self.chunks[0]
                take = min(n - got, len(c))
                out[got:got + take] = c[:take]
                got += take
                if take == len(c):
                    self.chunks.popleft()
                else:
                    self.chunks[0] = c[take:]
                self.count -= take
        return out


class AudioEngine(threading.Thread):
    def __init__(self, audio_cfg, journal, sink, test_tone=False, tap=None):
        super().__init__(daemon=True)
        self.cfg = audio_cfg
        self.journal = journal
        self.sink = sink                 # fonction qui recoit les octets PCM s16le stereo
        self.stop_event = threading.Event()
        self.channels = [Channel(c) for c in audio_cfg["channels"]]
        if test_tone and self.channels:
            self.channels[0].tone = True
        self.master_db = -90.0
        self.tap = tap                   # 0.19.0 : tap(numero, son) : le decodeur morse ecoute un poste

    def _open(self, ch):
        name = ch.cfg.get("device", "")
        if not name or sd is None:
            return
        with PA_LOCK:
            idx, info = _device_index(name)
        if idx is None:
            self.journal.write(tr("Son '%s' : peripherique '%s' introuvable") % (ch.cfg["label"], name))
            return
        nch = min(2, info["max_input_channels"])

        def cb(indata, frames, t, status, ch=ch, nch=nch):
            data = indata.astype(np.float32)
            if nch == 1:
                data = np.repeat(data, 2, axis=1)
            ch.push(data.copy())
        try:
            with PA_LOCK:
                ch.stream = sd.InputStream(device=idx, samplerate=RATE, channels=nch,
                                           dtype="float32", blocksize=480, callback=cb)
                ch.stream.start()
            self.journal.write(tr("Son '%s' : %s") % (ch.cfg["label"], name))
        except Exception as e:
            self.journal.write(tr("Son '%s' : ouverture impossible (%s)") % (ch.cfg["label"], e))
            ch.stream = None

    def run(self):
        if sd is None:
            self.journal.write(tr("Son : module sounddevice indisponible - le direct sera muet"))
        for ch in self.channels:
            self._open(ch)
        nxt = time.perf_counter()
        phase = 0
        while not self.stop_event.is_set():
            mix = np.zeros((BLOCK, 2), np.float32)
            for i, ch in enumerate(self.channels):
                if ch.tone:
                    t = (np.arange(BLOCK) + phase) / RATE
                    data = np.repeat((0.2 * np.sin(2 * math.pi * 800 * t)).astype(np.float32)[:, None], 2, 1)
                else:
                    data = ch.pull(BLOCK)
                if self.tap is not None:
                    self.tap(i, data)
                data = data * float(ch.cfg.get("gain", 1.0))
                peak = float(np.max(np.abs(data))) if data.size else 0.0
                ch.level_db = 20 * math.log10(peak) if peak > 1e-5 else -90.0
                if not ch.cfg.get("muted"):
                    mix += data
            phase += BLOCK
            np.clip(mix, -1.0, 1.0, out=mix)
            peak = float(np.max(np.abs(mix)))
            self.master_db = 20 * math.log10(peak) if peak > 1e-5 else -90.0
            self.sink((mix * 32767).astype("<i2").tobytes())
            nxt += BLOCK / RATE
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            elif delay < -0.5:
                nxt = time.perf_counter()
        for ch in self.channels:
            if ch.stream:
                try:
                    with PA_LOCK:
                        ch.stream.stop()
                        ch.stream.close()
                except Exception:
                    pass
                ch.stream = None

    def stop(self):
        self.stop_event.set()
