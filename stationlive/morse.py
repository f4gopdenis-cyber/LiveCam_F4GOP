# -*- coding: utf-8 -*-
"""0.19.0 : decodeur de morse (CW) a partir du son d'un poste.

Principe :
- le son (48 kHz) est ramene a 8 kHz ;
- la note du signal est trouvee toute seule (pic le plus fort entre 300 et 1500 Hz), ou fixee a la main ;
- toutes les 4 ms on mesure la force de cette note (fenetre de 8 ms) ;
- un seuil qui suit le bruit et le signal dit si la cle est baissee ou levee ;
- la longueur du point est apprise en continu : la vitesse (mots par minute) suit l'operateur ;
- les durees donnent points, traits et espaces, puis les lettres.
Tout se fait dans le fil du son, sans Qt : le texte decode est lu par la fenetre et par la video."""
import collections
import math
import threading
import time

import numpy as np

MORSE = {
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H",
    "..": "I", ".---": "J", "-.-": "K", ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P",
    "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z",
    "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4", ".....": "5", "-....": "6",
    "--...": "7", "---..": "8", "----.": "9",
    ".-.-.-": ".", "--..--": ",", "..--..": "?", "-..-.": "/", "-...-": "=", ".-.-.": "+", "-....-": "-",
    "-.--.": "(", "-.--.-": ")", ".----.": "'", "---...": ":", "-.-.-.": ";", ".-..-.": '"', ".--.-.": "@",
    "-.-.--": "!", "..--.-": "_",
    # signes de procedure courants en radio
    "...-.-": "<SK>", "-.--.": "<KN>", "...-.": "<SN>", "........": "<HH>", ".-...": "<AS>",
    "-.-.-": "<KA>",
}
MORSE["-.--."] = "<KN>"          # « ( » s'emploie surtout comme KN en radio
TO_MORSE = {v: k for k, v in MORSE.items() if len(v) == 1}
TO_MORSE["("] = "-.--."

FS = 8000                # frequence apres reduction
DECIM = 6                # 48000 / 6
WIN = 64                 # 8 ms : fenetre de mesure
HOP = 32                 # 4 ms : pas de mesure
TICK = HOP / FS          # duree d'un pas (s)


def wpm_from_dot(dot_s):
    return 1.2 / dot_s if dot_s > 0 else 0.0


def encode(text, wpm=20, freq=700, rate=48000, amp=0.5, farnsworth=None):
    """Fabrique le son morse d'un texte (pour les essais et le bouton « Essai »)."""
    dot = 1.2 / wpm
    seq = []                                  # (cle baissee ?, duree)
    words = text.upper().split()
    for wi, w in enumerate(words):
        for ci, ch in enumerate(w):
            code = TO_MORSE.get(ch)
            if not code:
                continue
            for ei, e in enumerate(code):
                seq.append((True, dot if e == "." else 3 * dot))
                if ei < len(code) - 1:
                    seq.append((False, dot))
            if ci < len(w) - 1:
                seq.append((False, 3 * dot))
        if wi < len(words) - 1:
            seq.append((False, 7 * dot))
    seq.append((False, 10 * dot))
    out = []
    t0 = 0
    ramp = int(0.004 * rate)                  # fronts adoucis (4 ms) comme un vrai poste
    for on, d in seq:
        n = int(round(d * rate))
        if on:
            t = (np.arange(n) + t0) / rate
            s = amp * np.sin(2 * math.pi * freq * t)
            r = min(ramp, n // 2)
            if r:
                env = np.ones(n)
                env[:r] = np.linspace(0, 1, r)
                env[-r:] = np.linspace(1, 0, r)
                s *= env
            out.append(s)
        else:
            out.append(np.zeros(n))
        t0 += n
    return np.concatenate(out).astype(np.float32)


class MorseDecoder:
    """Decodeur de morse. feed() recoit le son (mono ou stereo, 48 kHz, float32)."""

    def __init__(self, freq=None, max_chars=4000):
        self.lock = threading.Lock()
        self.fixed_freq = freq               # None = note trouvee toute seule
        self.max_chars = max_chars
        self.listening = False               # la fenetre du decodeur est ouverte
        self.testing = False                 # bouton « Essai » : le son du poste est mis de cote
        self.reset()

    # ------------------------------------------------------------------ etat
    def reset(self):
        """Tout recommencer : texte efface et signal reappris."""
        with self.lock:
            self.text = collections.deque(maxlen=self.max_chars)
            self.total = 0                   # change a chaque caractere (pour savoir quand redessiner)
            self._reset_signal()

    def restart(self):
        """Autre poste ou autre note : on reapprend le signal, le texte reste."""
        with self.lock:
            self._reset_signal()

    def _reset_signal(self):
        self._carry = np.zeros(0, np.float32)
        self._dec_rest = np.zeros(0, np.float32)
        self._hist_buf = collections.deque()
        self._hist_n = 0
        self.freq = float(self.fixed_freq or 700.0)
        self._since_fft = 0
        self.noise = 1e-4
        self.peak = 1e-3
        self.env = 0.0
        self.key = False
        self.run = 0                     # nombre de pas dans l'etat actuel
        self.dot = 0.060                 # 20 mots/minute pour commencer
        self.marks = collections.deque(maxlen=24)
        self.symbol = ""
        self.char_done = True
        self.word_done = True
        self.level = 0.0                 # 0..1 pour le petit vu-metre de la fenetre
        self.snr_db = 0.0
        self.last_activity = 0.0
        self._ref = None
        self._mute = False
        self._mags = collections.deque(maxlen=int(2 / TICK))
        self._nmeas = 0
        self.top = 0.0
        self._relearn = 0
        self._lock_emitted = 0

    def set_freq(self, freq):
        """Note fixe (Hz), ou None pour la trouver toute seule."""
        with self.lock:
            self.fixed_freq = float(freq) if freq else None
            if freq:
                self.freq = float(freq)

    @property
    def wpm(self):
        return wpm_from_dot(self.dot)

    def tail(self, n):
        with self.lock:
            return "".join(list(self.text)[-n:])

    def clear(self):
        with self.lock:
            self.text.clear()
            self.total += 1          # les lecteurs voient que ca a change
            self.symbol = ""

    def _emit(self, s):
        if self._mute:
            return
        if self._relearn > 0:
            self._lock_emitted += len(s)
        for c in s:
            self.text.append(c)
            self.total += 1

    # ------------------------------------------------------------------ son
    def feed(self, data, rate=48000):
        x = np.asarray(data, np.float32)
        if x.ndim == 2:
            x = x.mean(axis=1)
        dec = DECIM if rate == 48000 else max(1, int(round(rate / FS)))
        with self.lock:
            # reduction a 8 kHz : moyenne de dec echantillons (suffit pour une note < 1,5 kHz)
            x = np.concatenate([self._dec_rest, x])
            n = len(x) // dec * dec
            self._dec_rest = x[n:].copy()
            y = x[:n].reshape(-1, dec).mean(axis=1) if dec > 1 else x[:n]
            self._remember(y)
            buf = np.concatenate([self._carry, y])
            i = 0
            while i + WIN <= len(buf):
                self._measure(buf[i:i + WIN])
                i += HOP
            self._carry = buf[i:].copy()

    def _remember(self, y):
        """Garde les 2 dernieres secondes et cherche la note toutes les 0,25 s."""
        self._hist_buf.append(y)
        self._hist_n += len(y)
        while self._hist_n - len(self._hist_buf[0]) >= FS * 2:
            self._hist_n -= len(self._hist_buf.popleft())
        self._since_fft += len(y)
        if self.fixed_freq or self._since_fft < FS // 4:
            return
        self._since_fft = 0
        a = np.concatenate(self._hist_buf)[-FS * 2:]
        if len(a) < FS // 2 or float(np.max(np.abs(a))) < 1e-4:
            return
        spec = np.abs(np.fft.rfft(a * np.hanning(len(a))))
        f = np.fft.rfftfreq(len(a), 1.0 / FS)
        band = (f >= 300) & (f <= 1500)
        if not band.any():
            return
        sb = spec[band]
        k = int(np.argmax(sb))
        med = float(np.median(sb)) + 1e-9
        if sb[k] / med < 8:                   # pas de note nette : on garde l'ancienne
            return
        newf = float(f[band][k])
        # on reste sur la note actuelle si elle est presque aussi forte (pas de saut entre deux signaux)
        cur = int(np.argmin(np.abs(f[band] - self.freq)))
        lo, hi = max(0, cur - 3), min(len(sb), cur + 4)
        if abs(newf - self.freq) > 40 and sb[lo:hi].max() > 0.5 * sb[k]:
            return
        if abs(newf - self.freq) > 40:
            self.freq = newf
            self._relearn = 4                # nouveau signal : on relit les 2 dernieres secondes,
            self._lock_emitted = 0           # puis encore pendant 1 s (plus de points et de traits connus)
            self._replay(a)
        else:
            self.freq = newf
            if self._relearn > 0:
                self._relearn -= 1
                self._replay(a)

    def _replay(self, a):
        """Nouvelle note trouvee : on reapprend les niveaux et la vitesse sur les 2 dernieres secondes
        (sans rien ecrire), puis on les relit pour ecrire : le debut du message n'est pas perdu."""
        for _ in range(min(self._lock_emitted, len(self.text))):    # on reecrit ce qui a ete lu depuis
            self.text.pop()
            self.total -= 1
        self._lock_emitted = 0
        self.noise, self.peak = 1e-4, 1e-3
        self._mags.clear()
        self._nmeas = 0
        for emit in (False, True):
            self._mute = not emit
            self.key, self.run, self.symbol = False, 0, ""
            self.char_done = self.word_done = True
            self.marks.clear()
            for i in range(0, len(a) - WIN + 1, HOP):
                self._measure(a[i:i + WIN])
        self._mute = False
        self._carry = np.zeros(0, np.float32)

    def _measure(self, w):
        # force de la note (comme Goertzel) sur 8 ms, fenetre de Hann
        if self._ref is None or self._ref[0] != self.freq:
            ang = 2 * math.pi * self.freq / FS
            win = np.hanning(WIN)
            self._ref = (self.freq, win * np.exp(-1j * ang * np.arange(WIN)))
        mag = abs(complex(np.dot(w, self._ref[1]))) / (WIN / 4)
        self.env = mag
        # niveaux sur les 2 dernieres secondes : le bruit = les creux, le signal = les cretes
        self._mags.append(mag)
        self._nmeas += 1
        if self._nmeas % 8 == 0 or self._nmeas < 8:
            m = np.fromiter(self._mags, np.float64)
            self.noise = max(1e-7, float(np.percentile(m, 20)))
            self.top = float(np.percentile(m, 97))
        # crete qui suit le signal (montee immediate, descente en ~8 points) : suit le QSB
        tau = max(0.25, 8 * self.dot)
        self.peak = max(mag, self.peak * math.exp(-TICK / tau))
        self.peak = max(self.peak, self.noise * 1.01, 0.25 * self.top)
        self.snr_db = 20 * math.log10(max(self.top, self.peak) / max(self.noise, 1e-9))
        self.level = max(0.0, min(1.0, (mag - self.noise) / max(self.peak - self.noise, 1e-9)))
        squelch = self.snr_db < 15 or self.peak < 2.5 * self.noise                 # rien qui ressemble a un signal
        hi = self.noise + 0.50 * (self.peak - self.noise)
        lo = self.noise + 0.35 * (self.peak - self.noise)
        on = (not squelch) and (mag > (lo if self.key else hi))
        if on == self.key:
            self.run += 1
            if not on:
                self._silence(self.run * TICK)
            return
        dur = self.run * TICK
        if self.key:
            self._mark(dur)
        else:
            self._space(dur)
        self.key = on
        self.run = 1

    # ------------------------------------------------------------------ durees -> lettres
    def _mark(self, d):
        if d < max(0.012, self.dot * 0.3):        # craquement : ignore
            return
        self.last_activity = time.time()
        self.marks.append(d)
        thr = 2.0 * self.dot
        m = sorted(self.marks)
        if len(m) >= 2 and m[-1] > 2.0 * m[0]:
            # points et traits deja entendus : on coupe a l'endroit du plus grand ecart
            k = max(range(1, len(m)), key=lambda i: m[i] / m[i - 1])
            s, l = float(np.median(m[:k])), float(np.median(m[k:]))
            if l > 2.0 * s:
                thr = math.sqrt(s * l)
                self.dot += ((s + l / 3) / 2 - self.dot) * 0.5
        if d < thr:
            self.symbol += "."
            dot_est = d
        else:
            self.symbol += "-"
            dot_est = d / 3.0
        # apprentissage de la vitesse, entre 5 et 60 mots/minute
        dot_est = max(0.020, min(0.240, dot_est))
        self.dot += (dot_est - self.dot) * 0.2
        self.char_done = False
        self.word_done = False
        if len(self.symbol) > 9:                  # bruit : on oublie
            self.symbol = ""
            self.char_done = True

    def _space(self, d):
        self._silence(d, final=True)

    def _silence(self, d, final=False):
        if not self.char_done and d >= 2.0 * self.dot:
            self._emit(MORSE.get(self.symbol, "*") if self.symbol else "")
            self.symbol = ""
            self.char_done = True
        if self.char_done and not self.word_done and d >= 5.0 * self.dot:
            self._emit(" ")
            self.word_done = True
