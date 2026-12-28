# -*- coding: utf-8 -*-
"""Case 'Postes' : vumetre multi-echelles facon Kenwood (S, PO, SWR, COMP, ALC)
pour le poste actif, et une ligne compacte pour l'autre poste."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QWidget
from .i18n import tr

GREEN = QColor(61, 220, 151)
RED = QColor(255, 59, 59)
INK = QColor(35, 35, 35)
SRED = QColor(215, 40, 40)
FACE = QColor(236, 236, 230)
HALF_ANGLE = 38            # demi-ouverture de l'echelle, en degres
METER_W, METER_H = 316, 150
METER_MIN_H = 72           # 0.20.2 : cadran le plus petit encore lisible


def _font(px, bold=False, mono=False):
    f = QFont("Consolas" if mono else "Segoe UI")
    if mono:
        f.setStyleHint(QFont.Monospace)
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


def fmt_freq(hz):
    return "%d.%03d.%03d" % (hz // 1000000, hz // 1000 % 1000, hz % 1000) if hz else "-"


def draw_multimeter(p, r, frac, tx=False, online=True):
    """Cadran S / PO / SWR / COMP / ALC. frac = position de l'aiguille, 0..1."""
    k = r.width() / METER_W
    p.save()
    p.setClipRect(r.adjusted(-3, -3, 3, 3))
    p.setPen(QPen(QColor(220, 30, 30) if tx else QColor(15, 15, 15), 3 if tx else 2))
    p.setBrush(FACE if online else QColor(190, 190, 186))
    p.drawRoundedRect(r, 6, 6)
    cx, py = r.center().x(), r.bottom() + 95 * k

    def pt(f, R):
        a = math.radians(-HALF_ANGLE + 2 * HALF_ANGLE * f)
        return QPointF(cx + R * k * math.sin(a), py - R * k * math.cos(a))

    def arc(R, f0, f1, col, w):
        path = QPainterPath(pt(f0, R))
        for i in range(1, 31):
            path.lineTo(pt(f0 + (f1 - f0) * i / 30, R))
        p.setPen(QPen(col, w))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    def ticks(R, fs, col, ln=5, up=True):
        p.setPen(QPen(col, 1.4))
        for f in fs:
            p.drawLine(pt(f, R), pt(f, R + (ln if up else -ln)))

    def labels(R, items, col, px=11, bold=True):
        p.setFont(_font(px * k, bold))
        p.setPen(col)
        for f, t in items:
            q = pt(f, R)
            p.drawText(QRectF(q.x() - 20 * k, q.y() - 8 * k, 40 * k, 16 * k), Qt.AlignCenter, t)

    # echelle S
    R = 210
    arc(R, 0, .6, INK, 2)
    arc(R, .6, 1, SRED, 2.5)
    ticks(R, [i / 15 for i in range(10)], INK)
    ticks(R, [.6 + i * .4 / 6 for i in range(1, 7)], SRED)
    labels(R + 13, [(1 / 15, "1"), (3 / 15, "3"), (5 / 15, "5"), (7 / 15, "7"), (9 / 15, "9")], INK, 13)
    labels(R + 13, [(11 / 15, "+20"), (13 / 15, "+40")], SRED, 11)
    labels(R + 11, [(0.985, "+60dB")], SRED, 9)
    # PO
    R = 188
    arc(R, 0, 1, INK, 2)
    po = [(0, "0"), (.12, "5"), (.22, "10"), (.4, "25"), (.6, "50"), (.82, "100")]
    ticks(R, [f for f, _ in po] + [1.0], INK, up=False)
    labels(R - 14, po, INK, 10)
    labels(R - 13, [(0.97, "150W")], INK, 9)
    # SWR
    R = 166
    arc(R, 0, 1, INK, 1.6)
    sw = [(0, "1"), (.25, "1.5"), (.4, "2"), (.6, "3"), (1.0, "∞")]
    ticks(R, [f for f, _ in sw], INK, up=False)
    labels(R - 14, sw, INK, 10)
    # COMP + ALC
    R = 146
    arc(R, 0, .62, INK, 1.6)
    cp = [(0, "0"), (.31, "10"), (.62, "20")]
    ticks(R, [f for f, _ in cp], INK, up=False)
    labels(R - 14, cp, INK, 10)
    labels(R, [(.70, "dB")], INK, 10, False)
    arc(R - 24, 0.04, 0.34, SRED, 3)
    labels(R - 36, [(0.19, "ALC")], SRED, 10)
    # noms des echelles
    p.setFont(_font(10 * k, True))
    p.setPen(INK)
    for t, R in (("S", 210), ("PO", 188), ("SWR", 166), ("COMP", 146)):
        q = pt(0, R)
        p.drawText(QRectF(q.x() - 58 * k, q.y() - 7 * k, 50 * k, 14 * k), Qt.AlignRight | Qt.AlignVCenter, t)
    # aiguille
    p.setPen(QPen(QColor(200, 25, 25), 2))
    f = max(0.0, min(1.0, frac))
    p.drawLine(pt(f, 40), pt(f, 224))
    p.restore()


class RigPanel(QWidget):
    """Grand vumetre pour le poste actif, ligne compacte pour l'autre.
    L'aiguille monte vite et redescend doucement, comme un vrai galvanometre."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = None
        self.pinned = None          # poste choisi pour le grand vu-metre (None = automatique)
        self.on_pin = None          # rappel quand l'utilisateur change de poste
        self.accent = GREEN
        self.freq_col = None
        self.red = RED
        self.needle = 0.0
        self.target = 0.0
        self.meter_h = METER_H      # 0.20.2 : hauteur du cadran (plus petit sur un ecran bas)
        self.show_meter = True      # 0.24.0 : False quand le retour Twitch prend la place du cadran
        self.nb = 2
        self.setMinimumWidth(METER_W + 4)
        self._resize(2)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)
        self.setToolTip(tr("Clic sur un poste : il passe dans le grand vu-mètre\n"
                        "Double-clic : retour en automatique (le poste en émission ou manipulé)"))

    def set_colors(self, accent, freq_col, danger=None):
        self.accent, self.freq_col = accent, freq_col
        self.red = danger or RED
        self.update()

    def _resize(self, nb):
        self.nb = nb
        self.setFixedHeight(self.height_for(self.meter_h))

    def height_for(self, meter_h):
        """Hauteur de la case pour un cadran de meter_h pixels."""
        return (int(meter_h) if self.show_meter else 0) + 44 + (30 if self.nb > 1 else 0)

    def set_show_meter(self, on):
        self.show_meter = on
        self._resize(self.nb)
        self.update()

    def set_meter_height(self, h):
        h = max(METER_MIN_H, min(METER_H, int(h)))
        if h != self.meter_h:
            self.meter_h = h
            self._resize(self.nb)
            self.update()

    def _order(self):
        """Indice du poste montre en grand : celui choisi, sinon l'actif, sinon le premier."""
        st = self.state
        if not st or not st["rigs"]:
            return None
        if self.pinned is not None and 0 <= self.pinned < len(st["rigs"]):
            return self.pinned
        return st["active"] if st["active"] is not None else 0

    def mousePressEvent(self, ev):
        i = self._order()
        if i is None or ev.button() != Qt.LeftButton:
            return
        y = ev.position().y() if hasattr(ev, "position") else ev.pos().y()
        others = [j for j in range(len(self.state["rigs"])) if j != i]
        if others and y >= (self.meter_h if self.show_meter else 0) + 40:          # clic sur la ligne de l'autre poste
            self._set_pin(others[0])
        elif self.pinned is None:                 # clic sur le grand : on le garde
            self._set_pin(i)

    def mouseDoubleClickEvent(self, ev):
        self._set_pin(None)

    def _set_pin(self, idx):
        if idx == self.pinned:
            return
        self.pinned = idx
        if self.state:
            self.set_state(self.state)
        if self.on_pin:
            self.on_pin(idx)

    def set_state(self, state):
        self.state = state
        self._resize(len(state["rigs"]))
        i = self._order()
        r = state["rigs"][i] if i is not None else None
        if r is None or not r["connected"] or r["tx"]:
            self.target = 0.0          # emission : aiguille au repos (PO a venir)
        else:
            self.target = max(0.0, min(1.0, r["segments"] / 15.0))
        self.update()

    def _animate(self):
        d = self.target - self.needle
        if abs(d) < 0.002:
            return
        self.needle += d * (0.45 if d > 0 else 0.10)
        self.update()

    def paintEvent(self, ev):
        i = self._order()
        if i is None:
            return
        rigs = self.state["rigs"]
        r = rigs[i]
        txt = self.palette().color(QPalette.WindowText)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        online = r["connected"]
        tx = online and r["tx"]
        x0 = (self.width() - METER_W) / 2
        mw = METER_W * self.meter_h / METER_H
        mx = (self.width() - mw) / 2
        if self.show_meter:
            draw_multimeter(p, QRectF(mx, 2, mw, self.meter_h), self.needle, tx, online)
        if self.show_meter and len(rigs) > 1:      # poste choisi a la main : petite epingle ; sinon « AUTO »
            tag = QRectF(mx + 8 if self.meter_h > 120 else x0, 8, 46, 16)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(40, 40, 40, 150) if self.pinned is None else QColor(200, 25, 25, 200))
            p.drawRoundedRect(tag, 4, 4)
            p.setPen(QColor(255, 255, 255))
            p.setFont(_font(9, True))
            p.drawText(tag, Qt.AlignCenter, tr("AUTO") if self.pinned is None else tr("FIXÉ"))

        # ligne du poste actif
        top = self.meter_h if self.show_meter else 0
        y = top + 10
        p.setPen(self.red if tx else (self.accent if online else txt))
        p.setFont(_font(15, True))
        p.drawText(QRectF(x0 + 2, y, 78, 28), Qt.AlignLeft | Qt.AlignVCenter, r["label"])
        if online:
            p.setPen(self.freq_col or txt)
            p.setFont(_font(21, True, mono=True))
            p.drawText(QRectF(x0 + 80, y, 140, 28), Qt.AlignLeft | Qt.AlignVCenter, fmt_freq(r["freq"]))
            p.setPen(QPen(txt, 1.3))
            p.setBrush(Qt.NoBrush)
            mode = r["mode"] or "-"
            box = QRectF(x0 + 218, y + 3, 50, 22)
            p.drawRoundedRect(box, 5, 5)
            p.setFont(_font(12 if len(mode) <= 4 else 10, True))
            p.drawText(box, Qt.AlignCenter, mode)
            p.setPen(self.red if tx else txt)
            stext = "TX" if tx else r["s_text"]
            p.setFont(_font(14 if len(stext) <= 3 else 12, True, mono=True))
            p.drawText(QRectF(x0 + 270, y, METER_W - 270, 28), Qt.AlignRight | Qt.AlignVCenter, stext)
        else:
            p.setPen(txt)
            p.setFont(_font(14))
            p.drawText(QRectF(x0 + 84, y, 200, 28), Qt.AlignLeft | Qt.AlignVCenter, tr("hors ligne"))

        # ligne compacte de l'autre poste
        others = [o for j, o in enumerate(rigs) if j != i]
        if others:
            o = others[0]
            y2 = top + 46
            p.setPen(QPen(self.palette().color(QPalette.Mid), 1))
            p.drawLine(QPointF(x0, y2 - 3), QPointF(x0 + METER_W, y2 - 3))
            otx = o["connected"] and o["tx"]
            p.setOpacity(1.0 if otx else 0.55)
            p.setPen(self.red if otx else txt)
            p.setFont(_font(13, True))
            p.drawText(QRectF(x0 + 2, y2, 90, 24), Qt.AlignLeft | Qt.AlignVCenter, o["label"])
            if o["connected"]:
                p.setPen(self.freq_col or (self.red if otx else txt))
                p.setFont(_font(14, True, mono=True))
                p.drawText(QRectF(x0 + 80, y2, 140, 24), Qt.AlignLeft | Qt.AlignVCenter, fmt_freq(o["freq"]))
                p.setPen(self.red if otx else txt)
                p.setFont(_font(12, True))
                p.drawText(QRectF(x0 + 218, y2, 50, 24), Qt.AlignCenter, o["mode"] or "-")
                p.drawText(QRectF(x0 + 270, y2, METER_W - 270, 24), Qt.AlignRight | Qt.AlignVCenter,
                           "TX" if otx else o["s_text"])
            else:
                p.setFont(_font(12))
                p.drawText(QRectF(x0 + 84, y2, 200, 24), Qt.AlignLeft | Qt.AlignVCenter, tr("hors ligne"))
            p.setOpacity(1.0)
        p.end()
