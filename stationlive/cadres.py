# -*- coding: utf-8 -*-
"""0.11.0 : contours decoratifs autour de l'image du direct.

Le cadre entoure la zone de l'image au-dessus du bandeau des postes (et du bandeau defilant).
Tout est dessine ici avec Qt (meme rendu sous Windows 7, 10, 11 et Linux). Le cadre est dessine
une seule fois, puis decoupe en 4 bandes (haut, bas, gauche, droite) : chaque image du direct ne
fait que poser ces 4 bandes, le centre de l'image n'est jamais touche."""
import math
import random
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen

from .i18n import tr
from .overlay import Patch

STYLES = [("filet", tr("Filet simple")),
          ("double", tr("Double filet")),
          ("neon", tr("Néon lumineux")),
          ("viseur", tr("Coins de viseur")),
          ("dore", tr("Cadre doré")),
          ("arrondi", tr("Coins arrondis")),
          ("morse", tr("Morse (votre indicatif)")),
          ("noel", tr("Guirlande de Noël"))]
NOEL_PHASES = 4           # la guirlande clignote : 4 images, 2 par seconde
BULBS = [QColor(255, 50, 50), QColor(255, 200, 40), QColor(60, 140, 255), QColor(70, 220, 90),
         QColor(255, 120, 220), QColor(255, 250, 235)]
KINDS = [k for k, _ in STYLES]


def preview(fc, w=320, h=180, callsign="F4GOP"):
    """Petit apercu du contour (onglet Contour des reglages) sur un fond degrade."""
    from PySide6.QtGui import QPixmap
    img = QImage(w, h, QImage.Format_RGB32)
    p = QPainter(img)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor(70, 90, 130))
    g.setColorAt(1, QColor(140, 100, 80))
    p.fillRect(0, 0, w, h, g)
    if (fc or {}).get("enabled", True):
        fr, _ = render(dict(fc or {}, enabled=True), w, h, h / 1080.0 * 2.2, callsign)
        p.drawImage(0, 0, fr)
    p.end()
    return QPixmap.fromImage(img)

MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....",
    "I": "..", "J": ".---", "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.",
    "Q": "--.-", "R": ".-.", "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", "/": "-..-.",
}


def morse_units(text):
    """Suite (allume, longueur) en unites : point 1, trait 3, espace 1 / 3 / 7."""
    out = []
    words = [w for w in "".join(c for c in (text or "").upper() if c in MORSE or c == " ").split() if w]
    for wi, word in enumerate(words):
        for li, ch in enumerate(word):
            for si, sym in enumerate(MORSE[ch]):
                out.append((True, 1 if sym == "." else 3))
                if si < len(MORSE[ch]) - 1:
                    out.append((False, 1))
            if li < len(word) - 1:
                out.append((False, 3))
        out.append((False, 7))
    return out


def _col(hexa, default, alpha=255):
    c = QColor(hexa or default)
    if not c.isValid():
        c = QColor(default)
    c.setAlpha(alpha)
    return c


def _with_alpha(c, a):
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c


def thickness(fc, s):
    """Epaisseur de base du trait, en pixels de l'image."""
    return max(2.0, 9.0 * s * max(20, min(300, int((fc or {}).get("size", 100)))) / 100.0)


def _noel(p, w, h, t, phase):
    """Guirlande de sapin qui pend en festons le long des 4 bords, boules qui clignotent,
    noeuds rouges aux coins."""
    rng = random.Random(1225)                     # meme guirlande a chaque fois
    t = t * 1.7                                   # une guirlande bien fournie
    depth = t * 2.0                               # creux des festons
    e = t * 1.9                                   # distance du bord
    corners = [(e, e), (w - e, e), (w - e, h - e), (e, h - e)]
    inward = [(0, 1), (-1, 0), (0, -1), (1, 0)]  # vers le centre, pour chaque bord
    paths, lows = [], []
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(bx - ax, by - ay)
        n = max(2, int(round(L / (t * 17))))
        nx, ny = inward[i]
        for k in range(n):
            x0, y0 = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
            x1, y1 = ax + (bx - ax) * (k + 1) / n, ay + (by - ay) * (k + 1) / n
            mx, my = (x0 + x1) / 2 + nx * depth * 2, (y0 + y1) / 2 + ny * depth * 2
            path = QPainterPath(QPointF(x0, y0))
            path.quadTo(QPointF(mx, my), QPointF(x1, y1))
            paths.append(path)
            lows.append(QPointF((x0 + x1) / 2 + nx * depth, (y0 + y1) / 2 + ny * depth))
    greens = [QColor(20, 90, 40), QColor(30, 120, 50), QColor(45, 150, 60), QColor(70, 175, 80)]
    p.setPen(QPen(QColor(15, 60, 25), t * 0.5))
    p.setBrush(Qt.NoBrush)
    for path in paths:
        p.drawPath(path)
    # aiguilles de sapin, plus quelques brins dores
    for path in paths:
        L = path.length()
        steps = max(4, int(L / (t * 0.22)))
        for k in range(steps):
            pt = path.pointAtPercent(k / steps)
            for _ in range(3):
                a = rng.uniform(0, 2 * math.pi)
                r = t * rng.uniform(0.6, 1.3)
                p.setPen(QPen(rng.choice(greens), max(1.0, t * 0.22), Qt.SolidLine, Qt.RoundCap))
                p.drawLine(pt, QPointF(pt.x() + math.cos(a) * r, pt.y() + math.sin(a) * r))
            if rng.random() < 0.06:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 215, 90, 230))
                p.drawEllipse(QPointF(pt.x() + rng.uniform(-t, t), pt.y() + rng.uniform(-t, t)),
                              t * 0.18, t * 0.18)
    # boules au creux des festons et aux points d'accroche
    from PySide6.QtGui import QRadialGradient
    hooks = [path.pointAtPercent(0) for path in paths]
    spots = list(lows) + [c for c in hooks if min(abs(c.x() - x) + abs(c.y() - y) for x, y in corners) > t]
    rb = t * 0.6
    for i, c in enumerate(spots):
        col = BULBS[(i * 5) % len(BULBS)]
        lit = (i + phase) % NOEL_PHASES != 0 and (i * 3 + phase) % 5 != 0
        if lit:
            g = QRadialGradient(c, rb * 3.2)
            g.setColorAt(0, _with_alpha(col, 150))
            g.setColorAt(1, _with_alpha(col, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, rb * 3.2, rb * 3.2)
        body = col if lit else col.darker(260)
        g = QRadialGradient(QPointF(c.x() - rb * 0.35, c.y() - rb * 0.35), rb * 1.3)
        g.setColorAt(0, body.lighter(170) if lit else body.lighter(130))
        g.setColorAt(1, body)
        p.setPen(QPen(QColor(0, 0, 0, 90), max(1.0, t * 0.08)))
        p.setBrush(g)
        p.drawEllipse(c, rb, rb)
    # noeuds rouges aux 4 coins
    for cx, cy in corners:
        r = t * 1.05
        cx += r * 1.1 if cx < w / 2 else -r * 1.1
        cy += r * 0.3 if cy < h / 2 else -r * 1.6
        p.setPen(QPen(QColor(120, 0, 0), max(1.0, t * 0.12)))
        p.setBrush(QColor(210, 25, 35))
        for sgn in (-1, 1):
            path = QPainterPath(QPointF(cx, cy))
            path.cubicTo(QPointF(cx + sgn * r * 1.6, cy - r * 1.1), QPointF(cx + sgn * r * 1.6, cy + r * 1.1),
                         QPointF(cx, cy))
            p.drawPath(path)
            tail = QPainterPath(QPointF(cx, cy))
            tail.lineTo(QPointF(cx + sgn * r * 0.9, cy + r * 1.7))
            tail.lineTo(QPointF(cx + sgn * r * 0.35, cy + r * 1.5))
            tail.closeSubpath()
            p.drawPath(tail)
        p.drawEllipse(QPointF(cx, cy), r * 0.38, r * 0.38)
    return int(math.ceil(e + depth + t * 2.4))


def render(fc, w, h, s, callsign="", phase=0):
    """Dessine le cadre (style fc["style"]) sur une image transparente w x h.
    Renvoie (QImage, marge) : marge = largeur des bords ou quelque chose est dessine."""
    fc = fc or {}
    style = fc.get("style", "aucun")
    t = thickness(fc, s)
    col = _col(fc.get("color"), "#3DDC97")
    img = QImage(w, h, QImage.Format_RGBA8888_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    m = int(math.ceil(t * 2))
    if style == "filet":
        p.setPen(QPen(QColor(0, 0, 0, 110), t * 0.6))           # ombre interieure
        p.drawRect(QRectF(t * 1.2, t * 1.2, w - t * 2.4, h - t * 2.4))
        p.setPen(QPen(col, t, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(QRectF(t / 2, t / 2, w - t, h - t))
        m = int(math.ceil(t * 1.6))
    elif style == "double":
        p.setPen(QPen(col, t * 1.4, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.drawRect(QRectF(t * 0.7, t * 0.7, w - t * 1.4, h - t * 1.4))
        p.setPen(QPen(col, max(1.0, t * 0.6), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        d = t * 2.4
        p.drawRect(QRectF(d, d, w - 2 * d, h - 2 * d))
        m = int(math.ceil(d + t))
    elif style == "neon":
        r = QRectF(t * 2.5, t * 2.5, w - t * 5, h - t * 5)
        rad = t * 2.5
        for k, a in ((5.0, 35), (3.6, 60), (2.4, 100), (1.6, 160)):      # halo
            p.setPen(QPen(_with_alpha(col, a), t * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(r, rad, rad)
        p.setPen(QPen(col.lighter(115), t * 1.0))
        p.drawRoundedRect(r, rad, rad)
        p.setPen(QPen(QColor(255, 255, 255, 220), max(1.0, t * 0.35)))   # coeur blanc du tube
        p.drawRoundedRect(r, rad, rad)
        m = int(math.ceil(t * 5.2))
    elif style == "viseur":
        d = t * 3
        arm = min(w, h) * 0.12
        p.setPen(QPen(QColor(0, 0, 0, 120), t * 1.8, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        for pen in (None, QPen(col, t, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin)):
            if pen:
                p.setPen(pen)
            for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
                x = d if sx == 0 else w - d
                y = d if sy == 0 else h - d
                dx = arm if sx == 0 else -arm
                dy = arm if sy == 0 else -arm
                path = QPainterPath(QPointF(x + dx, y))
                path.lineTo(QPointF(x, y))
                path.lineTo(QPointF(x, y + dy))
                p.drawPath(path)
        # point rouge « REC » discret en haut a gauche
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 59, 59))
        p.drawEllipse(QPointF(d + t * 3.5, d + t * 3.5), t * 1.4, t * 1.4)
        m = int(math.ceil(d + t * 4.5))
        m = max(m, int(arm) + int(d) + int(t))     # les coins vont loin le long des bords
        m = int(min(m, min(w, h) // 3))
    elif style == "dore":
        b = t * 3.2                                             # largeur de la moulure
        g = QLinearGradient(0, 0, 0, b)
        light = QColor(232, 193, 90)                              # toujours dore
        dark = light.darker(190)
        mid = light.darker(125)
        for pos, c in ((0.0, dark), (0.35, light.lighter(130)), (0.6, mid), (1.0, dark)):
            g.setColorAt(pos, c)
        p.setPen(Qt.NoPen)
        # 4 trapezes pour un biseau propre aux coins
        sides = [
            ([(0, 0), (w, 0), (w - b, b), (b, b)], (0, 0, 0, b)),
            ([(0, h), (w, h), (w - b, h - b), (b, h - b)], (0, h, 0, h - b)),
            ([(0, 0), (0, h), (b, h - b), (b, b)], (0, 0, b, 0)),
            ([(w, 0), (w, h), (w - b, h - b), (w - b, b)], (w, 0, w - b, 0)),
        ]
        for pts, (x1, y1, x2, y2) in sides:
            gr = QLinearGradient(x1, y1, x2, y2)
            for pos, c in ((0.0, dark), (0.35, light.lighter(125)), (0.65, mid), (1.0, dark.darker(130))):
                gr.setColorAt(pos, c)
            path = QPainterPath(QPointF(*pts[0]))
            for pt in pts[1:]:
                path.lineTo(QPointF(*pt))
            path.closeSubpath()
            p.setBrush(gr)
            p.drawPath(path)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0, 0, 0, 140), max(1.0, t * 0.4)))          # filet sombre interieur
        p.drawRect(QRectF(b, b, w - 2 * b, h - 2 * b))
        p.setPen(QPen(light.lighter(140), max(1.0, t * 0.25)))
        p.drawRect(QRectF(b * 0.45, b * 0.45, w - b * 0.9, h - b * 0.9))
        # losanges aux coins
        p.setPen(QPen(dark, max(1.0, t * 0.2)))
        p.setBrush(light.lighter(115))
        for cx, cy in ((b / 2, b / 2), (w - b / 2, b / 2), (b / 2, h - b / 2), (w - b / 2, h - b / 2)):
            r = b * 0.42
            path = QPainterPath(QPointF(cx, cy - r))
            path.lineTo(QPointF(cx + r, cy))
            path.lineTo(QPointF(cx, cy + r))
            path.lineTo(QPointF(cx - r, cy))
            path.closeSubpath()
            p.drawPath(path)
        m = int(math.ceil(b + t * 0.4))
    elif style == "arrondi":
        rad = min(w, h) * 0.06 * max(0.5, min(3.0, t / (6.0 * s)))
        d = t * 0.5
        outside = QPainterPath()
        outside.addRect(QRectF(0, 0, w, h))
        inner = QPainterPath()
        inner.addRoundedRect(QRectF(d, d, w - 2 * d, h - 2 * d), rad, rad)
        p.setPen(Qt.NoPen)
        p.setBrush(_col(fc.get("bg"), "#0A1018"))
        p.drawPath(outside.subtracted(inner))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, t))
        p.drawRoundedRect(QRectF(d + t / 2, d + t / 2, w - 2 * d - t, h - 2 * d - t), rad, rad)
        m = int(math.ceil(rad + d + t))
    elif style == "morse":
        units = morse_units(callsign or "73") or morse_units("73")
        u = t * 2.2                                              # longueur d'une unite
        d = t * 1.5
        # perimetre parcouru dans le sens des aiguilles d'une montre
        segs = [((d, d), (w - d, d)), ((w - d, d), (w - d, h - d)),
                ((w - d, h - d), (d, h - d)), ((d, h - d), (d, d))]
        lengths = [abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in segs]
        total = sum(lengths)

        def point(pos):
            pos %= total
            for (a, b), L in zip(segs, lengths):
                if pos <= L:
                    f = pos / L if L else 0
                    return QPointF(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
                pos -= L
            return QPointF(*segs[0][0])

        period = sum(n for _, n in units) * u
        reps = max(1, int(total // period))
        u = total / (reps * sum(n for _, n in units))             # boucle exacte, sans coupure
        p.setPen(QPen(QColor(0, 0, 0, 120), t * 1.6, Qt.SolidLine, Qt.RoundCap))
        for pen in (None, QPen(col, t, Qt.SolidLine, Qt.RoundCap)):
            if pen:
                p.setPen(pen)
            pos = 0.0
            for _ in range(reps):
                for on, n in units:
                    L = n * u
                    if on:
                        a, b = pos + t * 0.5, pos + L - t * 0.5
                        if b - a < 0.5:
                            p.drawPoint(point(pos + L / 2))
                        else:
                            # un trait peut passer un coin : on le coupe en petits morceaux
                            k = max(1, int((b - a) / (t * 0.8)))
                            path = QPainterPath(point(a))
                            for i in range(1, k + 1):
                                path.lineTo(point(a + (b - a) * i / k))
                            p.drawPath(path)
                    pos += L
        m = int(math.ceil(d + t * 1.4))
    elif style == "noel":
        m = _noel(p, w, h, t, phase)
    p.end()
    m = max(1, min(m, w // 2, h // 2))
    op = max(0, min(100, int(fc.get("opacity", 100))))
    if op < 100:
        q = QImage(w, h, QImage.Format_RGBA8888_Premultiplied)
        q.fill(Qt.transparent)
        p = QPainter(q)
        p.setOpacity(op / 100.0)
        p.drawImage(0, 0, img)
        p.end()
        img = q
    return img, m


def strips(img, m, x0=0, y0=0):
    """Decoupe le cadre en 4 bandes (Patch) : haut, bas, gauche, droite."""
    w, h = img.width(), img.height()
    rects = [QRect(0, 0, w, m), QRect(0, h - m, w, m), QRect(0, m, m, h - 2 * m), QRect(w - m, m, m, h - 2 * m)]
    out = []
    for r in rects:
        if r.width() > 0 and r.height() > 0:
            out.append(Patch(x0 + r.x(), y0 + r.y(), img.copy(r)))
    return out


class Frame:
    """Cadre pret a poser ; recalcule seulement si les reglages ou la zone changent."""

    def __init__(self):
        self.key = None
        self.parts = []           # une liste de 4 bandes par etape d'animation

    def patches(self, fc, W, H, top, bottom, s, callsign="", now=None):
        fc = fc or {}
        if not fc.get("enabled") or fc.get("style") not in KINDS:
            return []
        zh = bottom - top
        if zh < 40 or W < 40:
            return []
        key = (str(sorted(fc.items())), W, top, bottom, round(s, 4), callsign if fc.get("style") == "morse" else "")
        if key != self.key:
            self.parts = []
            for ph in range(NOEL_PHASES if fc.get("style") == "noel" else 1):
                img, m = render(fc, W, zh, s, callsign, ph)
                self.parts.append(strips(img, m, 0, top))
            self.key = key
        if len(self.parts) == 1:
            return self.parts[0]
        now = time.monotonic() if now is None else now
        return self.parts[int(now * 2) % len(self.parts)]
