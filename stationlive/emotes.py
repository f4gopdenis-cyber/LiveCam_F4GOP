# -*- coding: utf-8 -*-
"""0.10.0 : reactions animees sur l'image du direct.

Un clic sur un bouton de reaction (fenetre principale) fait monter quelques emoticones sur la
video : elles apparaissent en grossissant, ondulent en montant, s'animent (clin d'oeil, coeur qui
bat, etoile qui tourne...) puis s'effacent. Tout est dessine ici (aucune police d'emoji requise,
meme rendu sous Windows 7, 10, 11 et Linux). Chaque emoticone est dessinee une seule fois en
NB_FRAMES etapes ; chaque image du direct ne fait que poser de petits morceaux deja prets."""
import math
import random
import threading
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient

from .i18n import tr
from .overlay import Patch

# (cle, nom affiche) dans l'ordre des boutons
EMOTES = [("sourire", tr("Sourire")), ("rire", tr("Rire")), ("clin", tr("Clin d'œil")),
          ("coeur", tr("Cœur")), ("pouce", tr("Pouce levé")), ("etoile", tr("Étoile")), ("73", tr("73"))]
KINDS = [k for k, _ in EMOTES]
SIDES = [("droite", tr("À droite")), ("centre", tr("Au centre")), ("gauche", tr("À gauche"))]
NB_FRAMES = 24            # etapes de l'animation interne (une boucle par seconde)
LIFE = 4.0                # duree de vie d'une emoticone (s)
MAX_ACTIVE = 60

JAUNE = QColor(255, 204, 51)
JAUNE_BORD = QColor(214, 140, 20)
BRUN = QColor(70, 40, 20)


# ------------------------------------------------------------------ dessin (r = rayon, ph = 0..1)
def _face(p, c, r):
    g = QRadialGradient(QPointF(c.x() - r * 0.35, c.y() - r * 0.4), r * 1.4)
    g.setColorAt(0, QColor(255, 236, 130))
    g.setColorAt(1, JAUNE)
    p.setPen(QPen(JAUNE_BORD, max(1.0, r * 0.06)))
    p.setBrush(g)
    p.drawEllipse(c, r, r)


def _eye(p, c, r, open_=1.0):
    p.setPen(Qt.NoPen)
    p.setBrush(BRUN)
    h = max(r * 0.03, r * 0.17 * open_)
    if open_ > 0.25:
        p.drawEllipse(c, r * 0.11, h)
    else:                                         # oeil ferme : un trait
        p.setPen(QPen(BRUN, max(1.0, r * 0.07), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(c.x() - r * 0.13, c.y()), QPointF(c.x() + r * 0.13, c.y()))


def _smile(p, c, r, depth=0.35):
    p.setPen(QPen(BRUN, max(1.0, r * 0.08), Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    path = QPainterPath(QPointF(c.x() - r * 0.48, c.y() + r * 0.2))
    path.quadTo(QPointF(c.x(), c.y() + r * (0.2 + depth * 2)), QPointF(c.x() + r * 0.48, c.y() + r * 0.2))
    p.drawPath(path)


def _blink(ph):
    """Ouverture de l'oeil : clignement bref vers la fin de la boucle."""
    d = abs(ph - 0.85)
    return 1.0 if d > 0.06 else d / 0.06


def draw_sourire(p, c, r, ph):
    _face(p, c, r)
    o = _blink(ph)
    _eye(p, QPointF(c.x() - r * 0.33, c.y() - r * 0.22), r, o)
    _eye(p, QPointF(c.x() + r * 0.33, c.y() - r * 0.22), r, o)
    _smile(p, c, r, 0.3 + 0.05 * math.sin(ph * 2 * math.pi))


def draw_rire(p, c, r, ph):
    _face(p, c, r)
    p.setPen(QPen(BRUN, max(1.0, r * 0.08), Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    for sx in (-1, 1):                            # yeux plisses ^ ^
        x = c.x() + sx * r * 0.33
        y = c.y() - r * 0.2
        p.drawLine(QPointF(x - r * 0.14, y + r * 0.06), QPointF(x, y - r * 0.08))
        p.drawLine(QPointF(x, y - r * 0.08), QPointF(x + r * 0.14, y + r * 0.06))
    o = 0.75 + 0.25 * abs(math.sin(ph * 4 * math.pi))      # bouche qui s'ouvre (hahaha)
    mouth = QPainterPath(QPointF(c.x() - r * 0.5, c.y() + r * 0.12))
    mouth.lineTo(QPointF(c.x() + r * 0.5, c.y() + r * 0.12))
    mouth.quadTo(QPointF(c.x(), c.y() + r * (0.12 + 0.9 * o)), QPointF(c.x() - r * 0.5, c.y() + r * 0.12))
    p.setPen(QPen(BRUN, max(1.0, r * 0.05)))
    p.setBrush(QColor(120, 30, 30))
    p.drawPath(mouth)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 120, 120))
    p.drawEllipse(QPointF(c.x(), c.y() + r * (0.12 + 0.55 * o)), r * 0.2, r * 0.1 * o)
    p.setBrush(QColor(110, 190, 255))             # larmes de rire
    for sx in (-1, 1):
        p.drawEllipse(QPointF(c.x() + sx * r * 0.62, c.y() - r * 0.02 + r * 0.12 * ph), r * 0.08, r * 0.12)


def draw_clin(p, c, r, ph):
    _face(p, c, r)
    _eye(p, QPointF(c.x() - r * 0.33, c.y() - r * 0.22), r)
    wink = 0.5 + 0.5 * math.cos(ph * 2 * math.pi)            # ferme au debut de la boucle
    _eye(p, QPointF(c.x() + r * 0.33, c.y() - r * 0.22), r, 1.0 - wink)
    _smile(p, QPointF(c.x() + r * 0.06, c.y()), r, 0.28)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 120, 90, 110))         # joues
    p.drawEllipse(QPointF(c.x() - r * 0.55, c.y() + r * 0.2), r * 0.14, r * 0.09)
    p.drawEllipse(QPointF(c.x() + r * 0.55, c.y() + r * 0.2), r * 0.14, r * 0.09)


def _heart_path(c, r):
    path = QPainterPath(QPointF(c.x(), c.y() + r * 0.9))
    path.cubicTo(QPointF(c.x() - r * 1.25, c.y() + r * 0.05), QPointF(c.x() - r * 0.85, c.y() - r * 1.0),
                 QPointF(c.x(), c.y() - r * 0.4))
    path.cubicTo(QPointF(c.x() + r * 0.85, c.y() - r * 1.0), QPointF(c.x() + r * 1.25, c.y() + r * 0.05),
                 QPointF(c.x(), c.y() + r * 0.9))
    return path


def draw_coeur(p, c, r, ph):
    beat = max(0.0, math.sin(ph * 4 * math.pi)) ** 3        # deux battements par seconde
    rr = r * (0.82 + 0.16 * beat)
    g = QRadialGradient(QPointF(c.x() - rr * 0.3, c.y() - rr * 0.4), rr * 1.5)
    g.setColorAt(0, QColor(255, 120, 140))
    g.setColorAt(1, QColor(225, 25, 60))
    p.setPen(QPen(QColor(150, 10, 40), max(1.0, r * 0.06)))
    p.setBrush(g)
    p.drawPath(_heart_path(c, rr))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 255, 255, 150))        # reflet
    p.drawEllipse(QPointF(c.x() - rr * 0.45, c.y() - rr * 0.35), rr * 0.16, rr * 0.1)


def draw_pouce(p, c, r, ph):
    p.save()
    p.translate(c)
    p.rotate(-8 + 10 * math.sin(ph * 2 * math.pi))           # le pouce se balance
    pen = QPen(JAUNE_BORD, max(1.0, r * 0.06))
    p.setPen(pen)
    p.setBrush(JAUNE)
    # pouce
    p.drawRoundedRect(QRectF(-r * 0.42, -r * 0.95, r * 0.38, r * 0.85), r * 0.18, r * 0.18)
    # poing (4 doigts replies)
    p.drawRoundedRect(QRectF(-r * 0.55, -r * 0.22, r * 1.05, r * 0.95), r * 0.22, r * 0.22)
    p.setPen(QPen(JAUNE_BORD, max(1.0, r * 0.05)))
    for k in range(1, 4):
        y = -r * 0.22 + k * r * 0.95 / 4
        p.drawLine(QPointF(r * 0.12, y), QPointF(r * 0.5, y))
    # manchette bleue
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(60, 130, 220))
    p.drawRoundedRect(QRectF(-r * 0.8, -r * 0.2, r * 0.3, r * 0.95), r * 0.06, r * 0.06)
    p.restore()


def draw_etoile(p, c, r, ph):
    p.save()
    p.translate(c)
    p.rotate(ph * 72)                             # un cinquieme de tour par boucle : rotation continue
    path = QPainterPath()
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r * (0.95 if k % 2 == 0 else 0.42)
        pt = QPointF(math.cos(a) * rr, math.sin(a) * rr)
        if k == 0:
            path.moveTo(pt)
        else:
            path.lineTo(pt)
    path.closeSubpath()
    g = QRadialGradient(QPointF(-r * 0.2, -r * 0.3), r * 1.3)
    g.setColorAt(0, QColor(255, 248, 180))
    g.setColorAt(1, QColor(255, 190, 20))
    p.setPen(QPen(QColor(200, 130, 0), max(1.0, r * 0.05)))
    p.setBrush(g)
    p.drawPath(path)
    p.restore()
    tw = 0.5 + 0.5 * math.sin(ph * 2 * math.pi)  # scintillement
    p.setPen(QPen(QColor(255, 255, 255, int(80 + 175 * tw)), max(1.0, r * 0.05), Qt.SolidLine, Qt.RoundCap))
    s = r * 0.22 * (0.5 + tw)
    sc = QPointF(c.x() + r * 0.62, c.y() - r * 0.62)
    p.drawLine(QPointF(sc.x() - s, sc.y()), QPointF(sc.x() + s, sc.y()))
    p.drawLine(QPointF(sc.x(), sc.y() - s), QPointF(sc.x(), sc.y() + s))


def draw_73(p, c, r, ph):
    # badge vert (73 = amities, en radioamateur), avec ondes radio qui partent
    p.setPen(Qt.NoPen)
    for k in range(2):
        q = (ph + k * 0.5) % 1.0
        col = QColor(61, 220, 151, int(170 * (1 - q)))
        p.setPen(QPen(col, max(1.0, r * 0.07)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r * (0.78 + 0.22 * q), r * (0.78 + 0.22 * q))
    g = QRadialGradient(QPointF(c.x() - r * 0.3, c.y() - r * 0.35), r * 1.2)
    g.setColorAt(0, QColor(90, 240, 175))
    g.setColorAt(1, QColor(20, 150, 95))
    p.setPen(QPen(QColor(10, 90, 60), max(1.0, r * 0.05)))
    p.setBrush(g)
    p.drawEllipse(c, r * 0.74, r * 0.74)
    f = QFont("Segoe UI")
    f.setPixelSize(max(6, int(r * 0.78)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255))
    p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, "73")


DRAW = {"sourire": draw_sourire, "rire": draw_rire, "clin": draw_clin, "coeur": draw_coeur,
        "pouce": draw_pouce, "etoile": draw_etoile, "73": draw_73}


def render(kind, size, ph=0.0):
    """QImage carree (size x size, fond transparent) de l'emoticone a l'etape ph (0..1)."""
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    DRAW.get(kind, draw_sourire)(p, QPointF(size / 2.0, size / 2.0), size * 0.44, ph)
    p.end()
    return img


def icon(kind, size=28):
    """Icone d'un bouton de reaction."""
    return QPixmap.fromImage(render(kind, size, 0.3))


# ------------------------------------------------------------------ animation dans le direct
class _Piece:
    """Morceau d'image pose comme un Patch (memes champs x, y, src, inv)."""
    __slots__ = ("x", "y", "src", "inv")

    def __init__(self, x, y, src, inv):
        self.x, self.y, self.src, self.inv = x, y, src, inv

    blend = Patch.blend


def _ease_out(t):
    return 1 - (1 - t) ** 2


class Reactions:
    """Emoticones en vol. fire() est appele par la fenetre (bouton) ; patches() par la composition."""

    def __init__(self, seed=None):
        self.lock = threading.Lock()
        self.active = []            # [kind, depart, x0 (fraction), phase d'ondulation, phase interne]
        self.frames = {}            # (kind, taille) -> [(src, inv)] * NB_FRAMES
        self.rng = random.Random(seed)

    def fire(self, kind, ec=None, now=None):
        """Lance une salve de l'emoticone kind (ec = reglages « emotes »)."""
        if kind not in DRAW:
            return
        ec = ec or {}
        now = time.monotonic() if now is None else now
        n = max(1, min(10, int(ec.get("count", 3))))
        base = {"gauche": 0.12, "centre": 0.5}.get(ec.get("side"), 0.86)
        with self.lock:
            for i in range(n):
                x0 = base + self.rng.uniform(-0.06, 0.06)
                self.active.append([kind, now + i * 0.22, x0, self.rng.uniform(0, 2 * math.pi),
                                    self.rng.random()])
            del self.active[:-MAX_ACTIVE]

    def busy(self):
        return bool(self.active)

    def _frames(self, kind, size):
        key = (kind, size)
        fr = self.frames.get(key)
        if fr is None:
            if len(self.frames) > 30:
                self.frames.clear()
            fr = []
            for k in range(NB_FRAMES):
                pt = Patch(0, 0, render(kind, size, k / NB_FRAMES))
                fr.append((pt.src, pt.inv))
            self.frames[key] = fr
        return fr

    def patches(self, ec, W, H, band, s, now=None):
        """Morceaux a poser sur l'image a cet instant (les plus anciennes dessous)."""
        if not self.active:
            return []
        now = time.monotonic() if now is None else now
        ec = ec or {}
        size = max(24, int(110 * s * max(30, min(300, int(ec.get("size", 100)))) / 100))
        with self.lock:
            self.active = [a for a in self.active if now - a[1] < LIFE]
            items = list(self.active)
        out = []
        y_start = H - band - size
        y_end = max(0, int(H * 0.18))
        for kind, t0, x0, wob, ph0 in items:
            t = now - t0
            if t < 0:
                continue
            u = t / LIFE
            fr = self._frames(kind, size)
            src, inv = fr[int(((t + ph0) % 1.0) * NB_FRAMES) % NB_FRAMES]
            # apparition : grossit de 30 % a 115 % puis 100 % ; disparition : s'efface sur la derniere seconde
            pop = 1.0
            if t < 0.35:
                q = t / 0.35
                pop = 0.3 + 0.85 * math.sin(q / 0.8 * math.pi / 2) if q < 0.8 else 1.15 - 0.15 * (q - 0.8) / 0.2
            alpha = min(1.0, t / 0.15, (LIFE - t) / 1.0)
            if abs(pop - 1.0) > 0.02:
                import cv2
                d = max(4, int(size * pop))
                src = cv2.resize(src, (d, d), interpolation=cv2.INTER_LINEAR)
                inv = cv2.resize(inv, (d, d), interpolation=cv2.INTER_LINEAR)
                if inv.ndim == 2:
                    inv = inv[:, :, None]
            if alpha < 0.999:
                a = max(0.0, alpha)
                src = (src * a).astype(np.uint16)
                inv = (255 - (255 - inv) * a).astype(np.uint16)
            h, w = src.shape[:2]
            cx = x0 * W + math.sin(wob + t * 2.4) * size * 0.45
            cy = y_start + size / 2 - (y_start - y_end) * _ease_out(u)
            x = int(max(0, min(W - w, cx - w / 2)))
            y = int(max(0, min(H - h, cy - h / 2)))
            out.append(_Piece(x, y, src, inv))
        return out
