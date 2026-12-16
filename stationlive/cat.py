# -*- coding: utf-8 -*-
"""Lecture CAT des postes Kenwood TS-990S / TS-890 (reprise de Station Overlay v1)."""
import collections
import math
import random
import threading
import time
from .i18n import tr

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

KENWOOD_MODES = {
    "1": "LSB", "2": "USB", "3": "CW", "4": "FM", "5": "AM",
    "6": "FSK", "7": "CW-R", "9": "FSK-R", "A": "PSK", "B": "PSK-R",
    "C": "LSB-D", "D": "USB-D", "E": "FM-D", "F": "AM-D",
    "G": "LSB-D2", "H": "USB-D2", "I": "FM-D2", "J": "AM-D2",
    "K": "LSB-D3", "L": "USB-D3", "M": "FM-D3", "N": "AM-D3",
}


MODELS = {
    "TS-990S": {"sm_cmd": "SM0;"},   # SM0 = recepteur principal
    "TS-890": {"sm_cmd": "SM;"},
}


BAUDS = [4800, 9600, 19200, 38400, 57600, 115200]


def smeter(raw, s9_raw, max_raw):
    """Valeur brute Kenwood -> (segments allumes sur 15, texte 'S7' / 'S9+20')."""
    s9_raw = max(1, s9_raw)
    max_raw = max(s9_raw + 1, max_raw)
    raw = max(0, min(raw, max_raw))
    if raw <= s9_raw:
        s = raw / s9_raw * 9
        return s, "S%d" % int(round(s))
    db = (raw - s9_raw) / (max_raw - s9_raw) * 60
    step = int(round(db / 10)) * 10
    return 9 + db / 10, ("S9+%d" % step) if step else "S9"


def fmt_power(watts):
    """0.13.0 : puissance affichée : « 100 W », « 5 W », « 0.5 W »."""
    if watts is None or watts <= 0:
        return ""
    return "%g W" % (round(watts) if watts >= 10 else round(watts, 1))


class PowerTimer:
    """0.13.0 : lecture de la puissance toutes les 2 s, abandonnée si le poste ne la donne pas."""

    def __init__(self, enabled, every=2.0):
        self.enabled, self.every = bool(enabled), every
        self.next = 0.0
        self.fails = 0

    def due(self):
        return self.enabled and self.fails < 3 and time.time() >= self.next

    def done(self, ok):
        self.next = time.time() + self.every
        self.fails = 0 if ok else self.fails + 1


class Journal:
    """Journal partage entre les fils et la fenetre."""

    def __init__(self, maxlen=500):
        self.lines = collections.deque(maxlen=maxlen)
        self.count = 0
        self.lock = threading.Lock()

    def write(self, msg):
        line = time.strftime("%H:%M:%S  ") + msg
        with self.lock:
            self.lines.append(line)
            self.count += 1
        try:
            print(line, flush=True)
        except Exception:
            pass

    def since(self, count):
        with self.lock:
            new = self.count - count
            return self.count, list(self.lines)[-new:] if new > 0 else []


class RigState:
    def __init__(self, rig_cfg):
        self.lock = threading.Lock()
        self.label = rig_cfg["label"]
        self.s9_raw = int(rig_cfg["s9_raw"])
        self.max_raw = int(rig_cfg["max_raw"])
        self.connected = False
        self.freq = 0
        self.mode = ""
        self.tx = False
        self.raw = 0
        self.last_change = 0.0
        # 0.13.0 : puissance et antenne affichées dans le bandeau
        self.antenna = str(rig_cfg.get("antenna") or "").strip()
        self.power_auto = bool(rig_cfg.get("power_auto", True))
        self.power_manual = float(rig_cfg.get("power") or 0)
        self.power_max = float(rig_cfg.get("power_max") or 100)
        self.power_read = None

    def set_connected(self, value):
        with self.lock:
            self.connected = value
            if not value:
                self.tx = False

    def update(self, freq=None, mode=None, tx=None, raw=None, power=None):
        with self.lock:
            now = time.time()
            if power is not None and power >= 0:
                self.power_read = power
            if freq is not None and freq != self.freq:
                self.freq, self.last_change = freq, now
            if mode is not None and mode != self.mode:
                self.mode, self.last_change = mode, now
            if tx is not None:
                if tx and not self.tx:
                    self.last_change = now
                self.tx = tx
            if raw is not None:
                self.raw = raw

    def snapshot(self):
        with self.lock:
            segs, text = smeter(self.raw, self.s9_raw, self.max_raw)
            return {
                "label": self.label,
                "connected": self.connected,
                "freq": self.freq,
                "mode": self.mode,
                "tx": self.tx,
                "segments": round(segs, 2),
                "s_text": text,
                "last_change": self.last_change,
                "power": self.power(),
                "antenna": self.antenna,
            }

    def power(self):
        """Puissance à afficher (W) : lue sur le poste si possible, sinon celle tapée ; None = rien."""
        if self.power_auto and self.power_read:
            return self.power_read
        return self.power_manual or None


def parse_kenwood_power(text):
    """« PC100 » -> 100 W ; Elecraft K4 « PC050L » = dixièmes de watt (5.0 W)."""
    body = text[2:]
    digits = body[:3]
    if len(digits) < 3 or not digits.isdigit():
        return None
    w = int(digits)
    return w / 10.0 if body[3:4] == "L" else w


class CatPoller(threading.Thread):
    def __init__(self, rig_cfg, state, journal, stop_event, poll_ms, debug=False):
        super().__init__(daemon=True)
        self.cfg = rig_cfg
        self.state = state
        self.journal = journal
        self.stop_event = stop_event
        self.poll = max(50, int(poll_ms)) / 1000.0
        self.debug = debug
        from .rigs import find_model          # catalogue de tous les postes de la famille Kenwood
        _, _, info = find_model(rig_cfg.get("brand"), rig_cfg.get("model"))
        self.sm_cmd = info.get("sm_cmd", "SM;")
        self.modes = info.get("modes", KENWOOD_MODES)
        # 0.7.3 (TS-990S) : l'émission arrive par Auto Information (TX… ; / RX;), pas par IF
        self.tx_ai = bool(info.get("tx_ai"))
        self.md_cmd = info.get("md_cmd", "MD;")
        self.no_if = False            # le poste ne répond pas à IF; : lecture par FA; MD; (TQ;)
        self.buf = b""
        self.pw = PowerTimer(rig_cfg.get("power_auto", True))       # 0.13.0 : PC; = puissance en W

    def log(self, msg):
        self.journal.write("%s : %s" % (self.cfg["label"], msg))

    def run(self):
        last_error = None
        while not self.stop_event.is_set():
            try:
                with serial.Serial(self.cfg["port"], int(self.cfg["baud"]),
                                   timeout=0.1, write_timeout=1,
                                   rtscts=bool(self.cfg.get("rtscts"))) as ser:
                    self.log(tr("port %s ouvert (%s bauds)") % (self.cfg["port"], self.cfg["baud"]))
                    last_error = None
                    self.loop(ser)
            except (serial.SerialException, OSError, ValueError) as e:
                self.state.set_connected(False)
                if str(e) != last_error:
                    self.log(tr("port %s indisponible (%s) - nouvel essai toutes les 3 s")
                             % (self.cfg["port"], e))
                    last_error = str(e)
                self.stop_event.wait(3)
        self.state.set_connected(False)

    def loop(self, ser):
        try:
            self._loop(ser)
        finally:
            if self.tx_ai:                           # rend le poste comme on l'a trouvé
                try:
                    ser.write(b"AI0;")
                except Exception:
                    pass

    def _loop(self, ser):
        silent = 0
        self.buf = b""
        ai_sent = False
        while not self.stop_event.is_set():
            if self.tx_ai and not ai_sent:
                self.send(ser, "AI2;")               # le poste dira lui-même TX / RX
                ai_sent = True
            got_if = self.read_status(ser)
            self.query(ser, self.sm_cmd, "SM")
            if got_if and self.pw.due():
                ans = self.query(ser, "PC;", "PC")
                self.pw.done(bool(ans) and parse_kenwood_power(ans) is not None)
            if got_if:
                if silent >= 5 or not self.state.connected:
                    self.log(tr("poste en ligne"))
                silent = 0
                self.state.set_connected(True)
            else:
                silent += 1
                ai_sent = False                      # poste rallumé : AI2 à redonner
                if silent == 5:
                    self.log(tr("aucune reponse du poste (eteint ? mauvaise vitesse ?)"))
                    self.state.set_connected(False)
            self.stop_event.wait(self.poll)

    def read_status(self, ser):
        """IF; d'abord ; si le poste n'y répond pas mais répond à FA;, lecture par FA; MD; (et TQ;
        pour l'émission quand le poste ne la donne pas par Auto Information)."""
        if not self.no_if:
            if self.query(ser, "IF;", "IF"):
                return True
            if not self.query(ser, "FA;", "FA"):
                return False
            self.no_if = True
            self.log(tr("pas de réponse à IF; : lecture par FA; / MD;"))
            return True
        if not self.query(ser, "FA;", "FA"):
            return False
        self.query(ser, self.md_cmd, "MD")
        if not self.tx_ai:
            self.query(ser, "TQ;", "TQ")
        return True

    def send(self, ser, cmd):
        if self.debug:
            self.log("-> %s" % cmd)
        ser.write(cmd.encode("ascii"))

    def query(self, ser, cmd, prefix):
        self.send(ser, cmd)
        deadline = time.time() + 0.5
        while time.time() < deadline:
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                self.buf += chunk
            while b";" in self.buf:
                frame, self.buf = self.buf.split(b";", 1)
                text = frame.decode("ascii", "replace").strip()
                if text:
                    self.handle(text)
                    if text.startswith(prefix):
                        return text
                    if text == "?":                  # commande refusée : inutile d'attendre
                        return None
        return None

    def handle(self, text):
        if self.debug:
            self.log("<- %s;" % text)
        if text.startswith("IF"):
            body = text[2:]
            # P1 freq(11) P2(5) P3 RIT/XIT(5) P4 P5 P6(1+1+1) P7(2) P8 TX/RX P9 mode
            if len(body) >= 28 and body[:11].isdigit():
                self.state.update(freq=int(body[:11]),
                                  tx=None if self.tx_ai else (body[26] == "1"),   # TS-990S : P8 toujours 0
                                  mode=self.modes.get(body[27], "?"))
        elif text.startswith("FA") and text[2:].isdigit():
            self.state.update(freq=int(text[2:]))
        elif text.startswith("TX"):                  # Auto Information : passage en émission
            self.state.update(tx=True)
        elif text == "RX":                           # Auto Information : retour en réception
            self.state.update(tx=False)
        elif text.startswith("TQ") and text[2:3] in ("0", "1"):
            self.state.update(tx=text[2] == "1")
        elif text.startswith("MD") and len(text) >= 3:
            if len(text) == 4 and text[2] == "1":   # TS-990S : MD1x = bande secondaire (Sub)
                return
            self.state.update(mode=self.modes.get(text[-1], "?"))
        elif text.startswith("PC"):
            w = parse_kenwood_power(text)
            if w is not None:
                self.state.update(power=w)
        elif text.startswith("SM"):
            digits = text[-4:]
            if digits.isdigit():
                self.state.update(raw=int(digits))


class DemoPoller(threading.Thread):
    """Postes simules, pour regler OBS sans radio."""

    def __init__(self, index, state, journal, stop_event):
        super().__init__(daemon=True)
        self.index, self.state, self.stop_event = index, state, stop_event
        journal.write(tr("%s : mode demo (poste simule)") % state.label)

    def run(self):
        self.state.set_connected(True)
        freq, mode = (14205000, "USB") if self.index == 0 else (7074000, "USB-D")
        t0 = time.time()
        while not self.stop_event.is_set():
            t = time.time() - t0
            if self.index == 0:
                tx = (t % 24) > 18          # emission 6 s toutes les 24 s
                raw = int(22 + 12 * math.sin(t / 2) + random.randint(-3, 3))
            else:
                tx = False
                if random.random() < 0.01:
                    freq += random.choice([-500, 500])
                raw = int(14 + 6 * math.sin(t / 3) + random.randint(-2, 2))
            self.state.update(freq=freq, mode=mode, tx=tx, raw=max(0, raw),
                              power=100 if self.index == 0 else 50)
            self.stop_event.wait(0.2)
