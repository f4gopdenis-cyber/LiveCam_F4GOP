# -*- coding: utf-8 -*-
"""Dessin du bandeau des postes et du badge ON AIR (meme aspect que la v1 pour OBS)."""
import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen
from .i18n import tr
from .cat import fmt_power

VERT = QColor(61, 220, 151)
ORANGE = QColor(255, 159, 28)
ROUGE = QColor(255, 59, 59)
TEXTE = QColor(232, 238, 245)
GRIS = QColor(125, 138, 153)
FOND = QColor(10, 16, 24, 215)
TRAIT = QColor(255, 255, 255, 23)
SEG_OFF = QColor(255, 255, 255, 26)
SEG_TX = QColor(255, 59, 59, 56)
NB_SEG = 15
PW_FOND = QColor(255, 159, 28, 60)       # 0.13.0 : pastille puissance
ANT_FOND = QColor(61, 220, 151, 50)      # 0.13.0 : pastille antenne


class Patch:
    """Morceau d'image RGBA premultiplie a poser sur la video."""

    def __init__(self, x, y, img):
        img = img.convertToFormat(QImage.Format_RGBA8888_Premultiplied)
        w, h = img.width(), img.height()
        arr = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, :w * 4]
        arr = arr.reshape(h, w, 4)
        self.x, self.y = x, y
        self.src = arr[:, :, 2::-1].astype(np.uint16)          # RGB -> BGR (premultiplie)
        self.inv = (255 - arr[:, :, 3:4]).astype(np.uint16)

    def blend(self, frame):
        h, w = self.src.shape[:2]
        region = frame[self.y:self.y + h, self.x:self.x + w]
        h, w = region.shape[:2]
        mixed = self.src[:h, :w] + (region.astype(np.uint16) * self.inv[:h, :w] + 127) // 255
        region[:] = np.minimum(mixed, 255).astype(np.uint8)


def fmt_freq(hz):
    if not hz:
        return "-"
    return "%d.%03d.%03d" % (hz // 1000000, hz // 1000 % 1000, hz % 1000)


def _font(size, bold=True, mono=False):
    f = QFont("Consolas" if mono else "Segoe UI")
    if mono:
        f.setStyleHint(QFont.Monospace)
    f.setPixelSize(max(6, int(size)))
    f.setBold(bold)
    return f


class OverlayRenderer:
    def __init__(self, width, height, freq_color=None, call_color=None, loc_color=None):
        self.W, self.H = width, height
        self.call_color = call_color or TEXTE
        self.loc_color = loc_color or GRIS
        self.freq_color = freq_color or TEXTE
        self.s = height / 1080.0

    def band_height(self, nb_rigs):
        return int((90 + 75 * max(0, nb_rigs - 1)) * self.s)

    def render(self, state, blink=True, onair=True):
        patches = []
        rigs = state["rigs"]
        if rigs or state.get("callsign"):
            patches.append(self._band(state))
        tx = [r for r in rigs if r["connected"] and r["tx"]]
        if tx and onair:                     # 0.18.0 : le voyant TX peut remplacer le badge
            patches.append(self._onair(tx[0]["label"] if len(rigs) > 1 else "", blink))
        return patches

    # ------------------------------------------------------------------ bandeau
    def _band(self, state):
        s, W = self.s, self.W
        rigs = state["rigs"]
        bh = self.band_height(len(rigs))
        img = QImage(W, bh, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.fillRect(0, 0, W, bh, FOND)
        p.fillRect(0, 0, W, max(2, int(3 * s)), VERT)

        # bloc station
        sw = 270 * s
        p.setPen(self.call_color)
        p.setFont(_font(48 * s))
        p.drawText(QRectF(34 * s, 0, sw, bh * 0.62), Qt.AlignLeft | Qt.AlignBottom, state["callsign"])
        p.setPen(self.loc_color)
        f = _font(22 * s, bold=False)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 5 * s)
        p.setFont(f)
        p.drawText(QRectF(34 * s, bh * 0.64, sw, bh * 0.3), Qt.AlignLeft | Qt.AlignTop, state["locator"])
        p.fillRect(QRectF(34 * s + sw, 3 * s, 1, bh), TRAIT)

        # lignes des postes
        x0 = 34 * s + sw + 34 * s
        n = max(1, len(rigs))
        rh = (bh - 3 * s) / n
        extra = any(r.get("power") or r.get("antenna") for r in rigs)   # 0.13.0 : puissance / antenne
        for i, r in enumerate(rigs):
            y = 3 * s + i * rh
            if i:
                p.fillRect(QRectF(x0 - 34 * s, y, W, 1), TRAIT)
            self._rig_row(p, r, x0, y, W - x0 - 34 * s, rh,
                          active=(i == state["active"]), idle=(n > 1 and i != state["active"]), extra=extra)
        p.end()
        return Patch(0, self.H - bh, img)

    def _rig_row(self, p, r, x, y, w, h, active, idle, extra=False):
        s = self.s
        p.setOpacity(0.42 if idle else 1.0)
        gap = 24 * s
        c_name, c_freq, c_mode, c_s = 180 * s, 340 * s, 140 * s, 140 * s
        # 0.13.0 : poste, puissance, antenne, fréquence, mode, S-mètre
        c_pw, c_ant = (110 * s, 230 * s) if extra else (0, 0)
        c_extra = c_pw + c_ant + 1.6 * gap if extra else 0
        c_meter = max(50 * s, w - c_name - c_extra - c_freq - c_mode - c_s - 4 * gap)
        tx = r["connected"] and r["tx"]

        p.setFont(_font(24 * s))
        p.setPen(ROUGE if tx else (VERT if active else TEXTE))
        p.drawText(QRectF(x, y, c_name, h), Qt.AlignLeft | Qt.AlignVCenter, r["label"])
        xf = x + c_name + gap
        if extra:
            self._pills(p, r, xf, y, h, c_pw, c_ant, tx and r.get("power"))
            xf += c_extra

        if not r["connected"]:
            p.setPen(GRIS)
            p.setFont(_font(26 * s, bold=False))
            p.drawText(QRectF(xf, y, c_freq, h), Qt.AlignRight | Qt.AlignVCenter, tr("hors ligne"))
            p.setOpacity(1.0)
            return

        p.setPen(self.freq_color)
        p.setFont(_font(46 * s, mono=True))
        p.drawText(QRectF(xf, y, c_freq, h), Qt.AlignRight | Qt.AlignVCenter, fmt_freq(r["freq"]))

        xm = xf + c_freq + gap
        box = QRectF(xm, y + h / 2 - 17 * s, c_mode, 34 * s)
        p.setPen(QPen(TEXTE, max(1.0, 2 * s)))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(box, 8 * s, 8 * s)
        p.setFont(_font(22 * s))
        p.drawText(box, Qt.AlignCenter, r["mode"] or "-")

        xs = xm + c_mode + gap
        sg = 4 * s
        segw = (c_meter - sg * (NB_SEG - 1)) / NB_SEG
        lit = 0 if tx else int(round(r["segments"]))
        p.setPen(Qt.NoPen)
        for k in range(NB_SEG):
            if tx:
                col = SEG_TX
            elif k < lit:
                col = ORANGE if k >= 9 else VERT
            else:
                col = SEG_OFF
            p.setBrush(col)
            p.drawRoundedRect(QRectF(xs + k * (segw + sg), y + h / 2 - 12 * s, segw, 24 * s), 3 * s, 3 * s)

        p.setPen(ROUGE if tx else TEXTE)
        p.setFont(_font(28 * s, mono=True))
        p.drawText(QRectF(xs + c_meter + gap, y, c_s, h), Qt.AlignLeft | Qt.AlignVCenter,
                   "TX" if tx else r["s_text"])
        p.setOpacity(1.0)

    def _pills(self, p, r, x, y, h, c_pw, c_ant, tx):
        """Pastilles puissance (rouge en émission) et antenne."""
        s = self.s
        f = _font(21 * s)
        p.setFont(f)
        top, ph = y + h / 2 - 17 * s, 34 * s
        pw = fmt_power(r.get("power"))
        if pw:
            box = QRectF(x, top, c_pw, ph)
            p.setPen(Qt.NoPen)
            p.setBrush(ROUGE if tx else PW_FOND)
            p.drawRoundedRect(box, ph / 2, ph / 2)
            p.setPen(QColor(255, 255, 255) if tx else ORANGE)
            p.drawText(box, Qt.AlignCenter, pw)
        ant = r.get("antenna") or ""
        if ant:
            box = QRectF(x + c_pw + 0.6 * 24 * s, top, c_ant, ph)
            p.setPen(Qt.NoPen)
            p.setBrush(ANT_FOND)
            p.drawRoundedRect(box, ph / 2, ph / 2)
            p.setPen(VERT)
            text = QFontMetricsF(f).elidedText(ant, Qt.ElideRight, c_ant - 24 * s)
            p.drawText(box, Qt.AlignCenter, text)
        p.setBrush(Qt.NoBrush)

    # ------------------------------------------------------------------ ON AIR
    def _onair(self, label, blink):
        s = self.s
        f_main, f_rig = _font(36 * s), _font(24 * s, bold=False)
        f_main.setLetterSpacing(QFont.AbsoluteSpacing, 3 * s)
        txt2 = ("  -  " + label) if label else ""
        wmain = QFontMetricsF(f_main).horizontalAdvance("ON AIR")
        wrig = QFontMetricsF(f_rig).horizontalAdvance(txt2)
        bw, bh = int(28 * s + 20 * s + 16 * s + wmain + wrig + 28 * s), int(68 * s)
        img = QImage(bw, bh, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(ROUGE)
        p.drawRoundedRect(QRectF(0, 0, bw, bh), 10 * s, 10 * s)
        if blink:
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(QRectF(28 * s, bh / 2 - 10 * s, 20 * s, 20 * s))
        p.setPen(QColor(255, 255, 255))
        x = 28 * s + 20 * s + 16 * s
        p.setFont(f_main)
        p.drawText(QRectF(x, 0, wmain + 4, bh), Qt.AlignLeft | Qt.AlignVCenter, "ON AIR")
        p.setFont(f_rig)
        p.drawText(QRectF(x + wmain, 0, wrig + 4, bh), Qt.AlignLeft | Qt.AlignVCenter, txt2)
        p.end()
        return Patch(int(self.W - 40 * s - bw), int(36 * s), img)
