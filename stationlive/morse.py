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
    # lettres
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H",
    "..": "I", ".---": "J", "-.-": "K", ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P",
    "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z",
    # chiffres
    "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4", ".....": "5", "-....": "6",
    "--...": "7", "---..": "8", "----.": "9",
    # ponctuation (UIT)
    ".-.-.-": ".", "--..--": ",", "..--..": "?", ".----.": "'", "-.-.--": "!", "-..-.": "/",
    "-.--.-": ")", "---...": ":", "-.-.-.": ";", "-....-": "-", "..--.-": "_", ".-..-.": '"',
    "...-..-": "$", ".--.-.": "@", "-...-": "=",
    # lettres accentuees et autres langues
    ".--.-": "À", ".-.-": "Ä", "-.-..": "Ç", "----": "CH", "..-..": "É", ".-..-": "È", "--.--": "Ñ",
    "---.": "Ö", "..--": "Ü", "..--.": "Ð", "--.-.": "Ĝ", ".---.": "Ĵ", "...-.": "Ŝ", ".--..": "Þ",
    "..-.-": "¿", "--...-": "¡",
    # signes de procedure (prosignes) employes en radio
    ".-.-.": "<AR>", "...-.-": "<SK>", "-.--.": "<KN>", ".-...": "<AS>", "-.-.-": "<KA>",
    "........": "<HH>", "...---...": "<SOS>", "-...-.-": "<BK>", "-.-..-..": "<CL>", "...-.--": "<VA>",
}
# pour fabriquer le son (essais, bouton « Essai ») : caracteres simples et prosignes <..>
TO_MORSE = {v: k for k, v in MORSE.items()}
TO_MORSE.update({"+": ".-.-.", "(": "-.--.", "&": ".-...", "Å": ".--.-", "Æ": ".-.-"})

FS = 8000                # frequence apres reduction
DECIM = 6                # 48000 / 6
WIN = 128                # 16 ms : fenetre de mesure (bande etroite : meilleur dans le bruit)
# 0.19.0 : largeur du filtre (comme les decodeurs CW sur PC) : fenetre plus longue = filtre plus etroit,
# meilleur dans le bruit mais moins rapide
FILTERS = {"large": 64, "moyen": 128, "etroit": 256}
HOP = 32                 # 4 ms : pas de mesure
TICK = HOP / FS          # duree d'un pas (s)
TH_HI, TH_LO = 0.50, 0.35   # seuils cle baissee / levee (entre le bruit et la crete)
PEAK_TOP, PEAK_TAU = 0.25, 0.25   # crete : au moins PEAK_TOP x les cretes des 2 s, descente PEAK_TAU s
COH_LAG = 2              # regularite de la note : phase comparee a COH_LAG mesures d'ecart
MIN_MARK = 0.3           # point le plus court accepte (en points)
SQUELCH_DB = 12          # squelch par defaut (reglable dans la fenetre du decodeur)


def wpm_from_dot(dot_s):
    return 1.2 / dot_s if dot_s > 0 else 0.0


def encode(text, wpm=20, freq=700, rate=48000, amp=0.5, weight=0.0, jitter=0.0, seed=0):
    """Fabrique le son morse d'un texte (pour les essais et le bouton « Essai »).
    weight : secondes ajoutees a chaque element et retirees aux espaces (manipulation « lourde ») ;
    jitter : irregularite d'une manipulation a la main (0,2 = +-20 % sur chaque duree)."""
    dot = 1.2 / wpm
    seq = []                                  # (cle baissee ?, duree)
    words = text.upper().split()
    for wi, w in enumerate(words):
        toks = []
        i = 0
        while i < len(w):
            j = w.find(">", i) if w[i] == "<" else -1
            if j > i:
                toks.append(w[i:j + 1])
                i = j + 1
            else:
                toks.append(w[i])
                i += 1
        for ci, ch in enumerate(toks):
            code = TO_MORSE.get(ch)
            if not code:
                continue
            for ei, e in enumerate(code):
                seq.append((True, dot if e == "." else 3 * dot))
                if ei < len(code) - 1:
                    seq.append((False, dot))
            if ci < len(toks) - 1:
                seq.append((False, 3 * dot))
        if wi < len(words) - 1:
            seq.append((False, 7 * dot))
    seq.append((False, 10 * dot))
    if weight or jitter:
        rng = np.random.default_rng(seed)
        seq = [(on, max(0.3 * dot, (d + (weight if on else -weight)) *
                         (1 + jitter * rng.uniform(-1, 1)))) for on, d in seq]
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

    def __init__(self, freq=None, max_chars=4000, squelch=SQUELCH_DB):
        self.lock = threading.Lock()
        self.win = WIN                       # largeur du filtre (voir FILTERS)
        self.spectrum = None                 # (frequences, niveaux en dB) pour le petit spectre de la fenetre
        self._sp_pow = None
        self.squelch_db = float(squelch)     # 0.19.0 : en dessous (signal / bruit en dB), rien n'est decode
        self.min_coh = 0.75                  # regularite minimale de la note pendant un point ou un trait
        self.fixed_freq = freq               # None = note trouvee toute seule
        self.max_chars = max_chars
        self.listening = False               # la fenetre du decodeur est ouverte
        self.rec, self.rec_left = None, 0    # enregistrement du son (bouton « Enregistrer 30 s »)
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
        self.marks = collections.deque(maxlen=12)
        self.gaps = collections.deque(maxlen=24)        # espaces entendus (pour les seuils)
        self._thr = (2.0 * self.dot, 5.0 * self.dot)
        self.symbol = ""
        self.char_done = True
        self.word_done = True
        self.level = 0.0                 # 0..1 pour le petit vu-metre de la fenetre
        self.snr_db = 0.0
        self.last_activity = 0.0
        self.last_good = 0.0             # derniere lettre ecrite (signal au-dessus du squelch)
        self._ref = None
        self._mute = False
        self._mags = collections.deque(maxlen=int(2 / TICK))
        self._nmeas = 0
        self.top = 0.0
        self._relearn = 0
        self._clock = 0                  # echantillons (8 kHz) recus
        self._replayed = False
        self._fft_n = 0
        self.tone_db = 0.0               # force de la note au-dessus du bruit voisin (squelch)
        self._emitted = collections.deque(maxlen=400)   # (moment, nombre de caracteres) ecrits
        self._pending = collections.deque()             # lettres qui attendent l'avis du squelch
        self._tones = collections.deque(maxlen=24)      # (moment, force de la note) des 3 dernieres s
        self._zs = collections.deque(maxlen=COH_LAG + 1)
        self._pend = 0
        self._coh_num, self._coh_den, self._coh_n = 0j, 0.0, 0
        self._gap_before = 0
        self.last_coh = 0.0

    def set_filter(self, name):
        with self.lock:
            self.win = FILTERS.get(name, WIN)
            self._carry = np.zeros(0, np.float32)

    def set_freq(self, freq):
        """Note fixe (Hz), ou None pour la trouver toute seule."""
        with self.lock:
            self.fixed_freq = float(freq) if freq else None
            if freq:
                self.freq = float(freq)

    @property
    def active(self):
        """Du CW a ete decode il y a moins de 4 s (sinon on n'affiche pas de vitesse)."""
        return time.time() - self.last_good < 4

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
        if s:
            self._pending.append((self._clock, s))

    def _judge(self):
        """Squelch : les lettres attendent ~0,5 s, le temps de mesurer la note avant ET apres elles.
        Si la note ressort du bruit, elles s'ecrivent ; sinon (bruit, parasites) elles sont jetees.
        Le debut d'un message n'est donc plus coupe par le squelch qui s'ouvre en retard."""
        self._tones.append((self._clock, self.tone_db))
        while self._pending and self._pending[0][0] <= self._clock - FS // 2:
            t, s = self._pending.popleft()
            # meilleure mesure parmi celles dont la seconde contient la lettre
            best = max((v for c, v in self._tones if t <= c <= t + FS), default=self.tone_db)
            if best >= self.squelch_db:
                if s.strip():
                    self.last_good = time.time()
                self._emitted.append((t, len(s)))
                for c in s:
                    self.text.append(c)
                    self.total += 1

    # ------------------------------------------------------------------ son
    def start_record(self, seconds=30):
        """Enregistre le son ecoute (pour l'envoyer et ameliorer le decodeur)."""
        with self.lock:
            self.rec = []
            self.rec_left = int(seconds * 48000)

    def take_record(self):
        """Son enregistre (float32 mono 48 kHz) quand c'est fini, sinon None."""
        with self.lock:
            if self.rec is None or self.rec_left > 0:
                return None
            out = np.concatenate(self.rec) if self.rec else np.zeros(0, np.float32)
            self.rec = None
            return out

    def feed(self, data, rate=48000):
        x = np.asarray(data, np.float32)
        if x.ndim == 2:
            x = x.mean(axis=1)
        dec = DECIM if rate == 48000 else max(1, int(round(rate / FS)))
        with self.lock:
            if self.rec is not None and self.rec_left > 0:      # sous le verrou : jamais trop long
                part = x[:self.rec_left].copy()
                self.rec.append(part)
                self.rec_left -= len(part)
            # reduction a 8 kHz : moyenne de dec echantillons (suffit pour une note < 1,5 kHz)
            x = np.concatenate([self._dec_rest, x])
            n = len(x) // dec * dec
            self._dec_rest = x[n:].copy()
            y = x[:n].reshape(-1, dec).mean(axis=1) if dec > 1 else x[:n]
            self._replayed = False
            self._remember(y)
            # apres une relecture, y a deja ete mesure : on reprend juste apres la derniere mesure
            buf = self._carry if self._replayed else np.concatenate([self._carry, y])
            i = 0
            win = self.win
            while i + win <= len(buf):
                self._measure(buf[i:i + win])
                i += HOP
            self._carry = buf[i:].copy()

    def _remember(self, y):
        """Garde les 2 dernieres secondes et cherche la note toutes les 0,25 s."""
        self._hist_buf.append(y)
        self._hist_n += len(y)
        self._clock += len(y)
        while self._hist_n - len(self._hist_buf[0]) >= FS * 2:
            self._hist_n -= len(self._hist_buf.popleft())
        self._since_fft += len(y)
        if self._since_fft < FS // 8:
            return
        self._since_fft = 0
        self._fft_n += 1
        a = np.concatenate(self._hist_buf)[-FS * 2:]
        if len(a) < FS // 2:
            return
        # squelch : la note ressort-elle du bruit autour d'elle ? (derniere seconde, raies de 1 Hz :
        # un signal faible ressort tres bien, le bruit et les parasites non)
        self.tone_db = self._tone_snr(a[-FS:], self.freq)
        self._judge()
        if True:                             # petit spectre (fenetre et video), 300 a 1500 Hz
            b = a[-FS // 2:]
            sp = np.abs(np.fft.rfft(b * np.hanning(len(b))))
            f = np.fft.rfftfreq(len(b), 1.0 / FS)
            sel = (f >= 300) & (f < 1500)
            v = sp[sel][:len(sp[sel]) // 2 * 2].reshape(-1, 2).max(axis=1)
            pw = v * v                       # moyenne glissante (~1 s) : le spectre ne clignote pas
            if self._sp_pow is not None and len(self._sp_pow) == len(pw):
                pw = 0.7 * self._sp_pow + 0.3 * pw
            self._sp_pow = pw
            self.spectrum = (f[sel][:len(v) * 2:2] + 1, 10 * np.log10(pw + 1e-18))
        if self.fixed_freq or self._fft_n % 2:
            return
        spec = np.abs(np.fft.rfft(a * np.hanning(len(a))))
        f = np.fft.rfftfreq(len(a), 1.0 / FS)
        band = (f >= 300) & (f <= 1500)
        if not band.any():
            return
        sb = spec[band]
        k = int(np.argmax(sb))
        newf = float(f[band][k])
        if self._tone_snr(a, newf) < 14:      # pas de note nette : on garde l'ancienne
            return
        # on reste sur la note actuelle si elle est presque aussi forte (pas de saut entre deux signaux)
        cur = int(np.argmin(np.abs(f[band] - self.freq)))
        lo, hi = max(0, cur - 3), min(len(sb), cur + 4)
        if abs(newf - self.freq) > 40 and sb[lo:hi].max() > 0.5 * sb[k]:
            return
        if abs(newf - self.freq) > 40:
            self.freq = newf
            self.tone_db = self._tone_snr(a[-FS:], newf)
            self._relearn = 4                # nouveau signal : on relit les 2 dernieres secondes,
            self._replay(a)
        else:
            self.freq = newf
            if self._relearn > 0:
                self._relearn -= 1
                self._replay(a)

    @staticmethod
    def _tone_snr(a, freq):
        """Force de la note par rapport au bruit autour d'elle (+-150 Hz), en dB."""
        if len(a) < FS // 4:
            return 0.0
        spec = np.abs(np.fft.rfft(a * np.hanning(len(a))))
        f = np.fft.rfftfreq(len(a), 1.0 / FS)
        near = np.abs(f - freq)
        pk = spec[near <= 12]
        left = spec[(f >= freq - 150) & (f <= freq - 25)]
        right = spec[(f >= freq + 25) & (f <= freq + 150)]
        if not len(pk) or not len(left) or not len(right):
            return 0.0
        # le cote le plus bruyant : au bord du filtre du poste, l'autre cote est vide
        ref = max(float(np.median(left)), float(np.median(right)))
        return 20 * math.log10(float(pk.max()) / (ref + 1e-12) + 1e-12)

    def _replay(self, a):
        """Nouvelle note trouvee : on reapprend les niveaux et la vitesse sur les 2 dernieres secondes
        (sans rien ecrire), puis on les relit pour ecrire : le debut du message n'est pas perdu."""
        start = self._clock - len(a)          # ce qui a ete ecrit pendant ces 2 s est reecrit
        self._pending.clear()
        while self._emitted and self._emitted[-1][0] >= start:
            for _ in range(min(self._emitted.pop()[1], len(self.text))):
                self.text.pop()
                self.total -= 1
        self.noise, self.peak = 1e-4, 1e-3
        self._mags.clear()
        self._nmeas = 0
        for emit in (False, True):
            self._mute = not emit
            self.key, self.run, self.symbol = False, 0, ""
            self._coh_num, self._coh_den, self._coh_n, self._gap_before = 0j, 0.0, 0, 0
            self._pend = 0
            self.char_done = self.word_done = True
            self.marks.clear()
            self.gaps.clear()
            i = 0
            while i + self.win <= len(a):
                self._measure(a[i:i + self.win])
                i += HOP
        self._mute = False
        self._carry = a[i:].copy()
        self._replayed = True

    def _measure(self, w):
        # force de la note (comme Goertzel) sur 8 ms, fenetre de Hann
        n = len(w)
        if self._ref is None or self._ref[0] != self.freq or len(self._ref[1]) != n:
            ang = 2 * math.pi * self.freq / FS
            self._ref = (self.freq, np.hanning(n) * np.exp(-1j * ang * np.arange(n)))
        z = complex(np.dot(w, self._ref[1]))
        mag = abs(z) / (n / 4)
        self.env = mag
        # regularite de la note : un vrai signal garde la meme phase d'une mesure a l'autre (8 ms plus
        # tard), le bruit et les parasites non. Comptee pendant chaque element (cle baissee).
        self._zs.append(z)
        # niveaux sur les 2 dernieres secondes : le bruit = les creux, le signal = les cretes
        self._mags.append(mag)
        self._nmeas += 1
        if self._nmeas % 8 == 0 or self._nmeas < 8:
            m = np.fromiter(self._mags, np.float64)
            self.noise = max(1e-7, float(np.percentile(m, 20)))
            self.top = float(np.percentile(m, 97))
        # crete qui suit le signal (montee immediate, descente en ~8 points) : suit le QSB
        tau = max(PEAK_TAU, 8 * self.dot)
        if self.key or self.run * TICK < 4 * self.dot:      # pendant une pause, la crete ne baisse pas :
            self.peak = max(mag, self.peak * math.exp(-TICK / tau))     # le 1er trait apres reste juste
        else:
            self.peak = max(mag, self.peak)
        self.peak = max(self.peak, self.noise * 1.01, PEAK_TOP * self.top)
        self.snr_db = self.tone_db
        self.level = max(0.0, min(1.0, (mag - self.noise) / max(self.peak - self.noise, 1e-9)))
        squelch = self.peak < 1.5 * self.noise          # le vrai squelch est applique aux lettres (_judge)                 # rien qui ressemble a un signal
        hi = self.noise + TH_HI * (self.peak - self.noise)
        lo = self.noise + TH_LO * (self.peak - self.noise)
        on = (not squelch) and (mag > (lo if self.key else hi))
        # regularite de la note pendant l'element en cours (voir plus haut)
        if not on and not self.key:
            self._coh_num, self._coh_den, self._coh_n = 0j, 0.0, 0
        elif on and len(self._zs) > COH_LAG:
            z2 = self._zs[0]
            self._coh_num += z * z2.conjugate()
            self._coh_den += abs(z) * abs(z2)
            self._coh_n += 1
        # un changement n'est pris que s'il dure ~0,4 point : un petit trou dans un trait (QSB,
        # AGC du poste) ne le coupe plus en point + trait (M lu W), un craquement ne fait plus de point
        need = max(2, int(round(0.35 * self.dot / TICK)))
        if on == self.key:
            self.run += self._pend + 1
            self._pend = 0
        else:
            self._pend += 1
            if self._pend < need:
                return
            dur = self.run * TICK
            if self.key:
                coh = abs(self._coh_num) / self._coh_den if self._coh_den > 0 and self._coh_n >= 2 else 0.0
                self.last_coh = coh
                if coh >= self.min_coh:
                    self._mark(dur)
                    self.key, self.run, self._pend = False, self._pend, 0
                else:                             # bruit : on fait comme si la cle etait restee levee
                    self.key, self.run, self._pend = False, self._gap_before + self.run + self._pend, 0
            else:
                self._space(dur)
                self._gap_before = self.run
                self.key, self.run, self._pend = True, self._pend, 0
        if not self.key:
            self._silence(self.run * TICK)

    # ------------------------------------------------------------------ durees -> lettres
    def _mark(self, d):
        if d < max(0.012, self.dot * MIN_MARK):   # craquement, bouffee de bruit : ignore
            return
        self.last_activity = time.time()
        # la vitesse n'apprend que sur un vrai signal (pas sur le bruit : elle ne monte plus a 60 WPM)
        learn = self._mute or self.tone_db >= self.squelch_db - 3
        if learn:
            self.marks.append(d)
        thr = 2.0 * self.dot
        m = sorted(x for x in self.marks if x >= 0.3 * float(np.median(self.marks)))     # sans les bouts (trous, craquements)
        if learn and len(m) >= 2 and m[-1] > 2.0 * m[0]:
            # points et traits deja entendus : on coupe a l'endroit du plus grand ecart
            k = max(range(1, len(m)), key=lambda i: m[i] / m[i - 1])
            s, l = float(np.median(m[:k])), float(np.median(m[k:]))
            if 2.0 < l / s < 5.0:                 # un trait vaut ~3 points (2 a 5 a la main)
                thr = math.sqrt(s * l)
                # les traits (longs) donnent la vitesse plus surement que les points
                self.dot += ((0.3 * s + 0.7 * l / 3) - self.dot) * 0.5
        if d < thr:
            self.symbol += "."
            dot_est = d
        else:
            self.symbol += "-"
            dot_est = d / 3.0
        # apprentissage de la vitesse, entre 5 et 60 mots/minute
        dot_est = max(0.020, min(0.240, dot_est))
        if learn:
            self.dot += (dot_est - self.dot) * 0.2
        self.char_done = False
        self.word_done = False
        self._thr = self._thresholds()
        if len(self.symbol) > 9:                  # bruit (rien n'a plus de 9 elements, SOS) : on oublie
            self.symbol = ""
            self.char_done = True

    def _space(self, d):
        self._silence(d, final=True)
        self.gaps.append(d)

    def _thresholds(self):
        """Seuils fin de lettre / fin de mot. Manipulation « lourde » (elements longs, espaces courts)
        ou « legere » : on mesure l'espace entre elements d'une lettre (gap) et le point (marque).
        unite u = (point + gap) / 2, poids w = (point - gap) / 2 ; entre elements u - w, entre lettres
        3u - w, entre mots 7u - w : on coupe a mi-chemin (2u - w et 5u - w)."""
        d = self.dot
        small = [g for g in self.gaps if g < 2.0 * d]
        if len(small) < 4:
            return 2.0 * d, 5.0 * d
        g1 = float(np.median(small))
        g1 = max(0.4 * d, min(1.6 * d, g1))
        u, w = (d + g1) / 2, (d - g1) / 2
        return max(1.5 * g1, 2 * u - w), 5 * u - w

    def _silence(self, d, final=False):
        char_thr, word_thr = self._thr
        if not self.char_done and d >= char_thr:
            self._emit(MORSE.get(self.symbol, "*") if self.symbol else "")
            self.symbol = ""
            self.char_done = True
        if self.char_done and not self.word_done and d >= word_thr:
            self._emit(" ")
            self.word_done = True
