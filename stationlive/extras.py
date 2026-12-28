# -*- coding: utf-8 -*-
"""Elements ajoutes a la video : encadre meteo, image fixe (logo), diaporama, ecran de pause."""
import math
import os
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QRadialGradient

from .overlay import Patch
from .i18n import tr

IMG_EXT = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
CORNERS = [("haut-gauche", tr("En haut à gauche")), ("haut-droite", tr("En haut à droite")),
           ("bas-gauche", tr("En bas à gauche")), ("bas-droite", tr("En bas à droite")), ("centre", tr("Au centre")),
           ("libre", tr("Libre (placé à la souris)"))]
DEFAULT_CORNER = {"weather": "haut-gauche", "logo": "bas-droite", "slideshow": "bas-gauche", "colle": "centre",
                  "bulle": "centre", "horloge": "bas-droite", "morse": "bas-gauche", "tchat": "bas-gauche"}


def _font(px, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


TOP_RESERVE = [0]        # 0.9.0 : hauteur du bandeau defilant quand il est en haut (rien ne se pose dessous)


def place(corner, w, h, W, H, band, s, pos=None):
    """Position (x, y) d'un element w x h : dans un coin, ou la ou il a ete pose a la souris
    (pos = [x, y] en fraction de l'image). Jamais sur le bandeau ni hors de l'image."""
    if corner == "libre":
        if pos:
            x = int(float(pos[0]) * W)
            y = int(float(pos[1]) * H)
            return max(0, min(x, W - w)), max(0, min(y, H - band - h))
        corner = "haut-gauche"
    m = int(36 * s)
    bottom = H - band - m
    top = m + TOP_RESERVE[0] + (int(90 * s) if corner == "haut-droite" else 0)     # sous le badge ON AIR
    if corner == "haut-gauche":
        return m, m + TOP_RESERVE[0]
    if corner == "haut-droite":
        return W - w - m, top
    if corner == "bas-gauche":
        return m, max(m, bottom - h)
    if corner == "bas-droite":
        return W - w - m, max(m, bottom - h)
    return (W - w) // 2, max(m, (H - band - h) // 2)


LOGO_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo_livecam.png")
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "livecam.ico")


def load_qimage(path):
    if not path or not os.path.isfile(path):
        return None
    img = QImage(path)
    return None if img.isNull() else img


class AnimatedImage:
    """0.17.0 : GIF anime (image collee) : toutes ses images et leur duree, lues une fois."""
    MAX_FRAMES = 300
    MAX_W = 1280                    # assez pour la video, sans remplir la memoire

    def __init__(self, path):
        from PySide6.QtGui import QImageReader
        self.frames, self.delays = [], []
        r = QImageReader(path)
        r.setAutoTransform(True)
        while len(self.frames) < self.MAX_FRAMES:
            img = r.read()
            if img.isNull():
                break
            if img.width() > self.MAX_W:
                img = img.scaledToWidth(self.MAX_W, Qt.SmoothTransformation)
            d = r.nextImageDelay()
            self.frames.append(img.convertToFormat(QImage.Format_ARGB32_Premultiplied))
            self.delays.append(d if d >= 20 else 100)        # comme les navigateurs : 0 ou 10 ms -> 0,1 s
            if not r.canRead():
                break
        self.total = sum(self.delays) or 1

    def animated(self):
        return len(self.frames) > 1

    def index(self, now=None):
        """Numero de l'image a montrer maintenant (l'animation tourne en boucle)."""
        if len(self.frames) < 2:
            return 0
        t = int((time.time() if now is None else now) * 1000) % self.total
        for i, d in enumerate(self.delays):
            if t < d:
                return i
            t -= d
        return len(self.frames) - 1


def is_animated_gif(data):
    """Octets d'un GIF qui a plusieurs images ?"""
    if not data or not bytes(data[:4]) == b"GIF8":
        return False
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    from PySide6.QtGui import QImageReader
    buf = QBuffer()
    buf.setData(QByteArray(bytes(data)))
    buf.open(QIODevice.ReadOnly)
    r = QImageReader(buf, b"gif")
    return r.imageCount() > 1 or (r.read() is not None and r.canRead())


def image_patch(img, corner, size_pct, opacity, W, H, band, s, frame=True, pos=None):
    """Image (logo, carte QSL...) mise a l'echelle : size_pct = largeur en % de la video."""
    if img is None:
        return None
    tw = max(16, int(W * max(3, min(90, size_pct)) / 100))
    sc = img.scaledToWidth(tw, Qt.SmoothTransformation)
    max_h = int((H - band) * 0.8)
    if sc.height() > max_h:
        sc = img.scaledToHeight(max_h, Qt.SmoothTransformation)
    b = max(2, int(3 * s)) if frame else 0
    out = QImage(sc.width() + 2 * b, sc.height() + 2 * b, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setOpacity(max(0.1, min(1.0, opacity / 100.0)))
    if frame:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(10, 16, 24, 210))
        p.drawRoundedRect(QRectF(0, 0, out.width(), out.height()), 6 * s, 6 * s)
    p.drawImage(b, b, sc)
    p.end()
    x, y = place(corner, out.width(), out.height(), W, H, band, s, pos)
    return Patch(int(x), int(y), out)


# ------------------------------------------------------------------ 0.16.0 : bulle de texte
BUBBLE_STYLES = [("bulle", tr("Bulle (bande dessinée)")), ("pensee", tr("Pensée (petits ronds)")),
                 ("cadre", tr("Cadre sans pointe"))]
BUBBLE_TAILS = [("bas-gauche", tr("En bas à gauche")), ("bas-droite", tr("En bas à droite")),
                ("haut-gauche", tr("En haut à gauche")), ("haut-droite", tr("En haut à droite"))]


def _bubble_text(text, width, max_h, style, bold):
    """Police et hauteur du corps de la bulle : la police suit la largeur, plus petite si le texte est long."""
    from PySide6.QtGui import QFontMetricsF
    px = width * 0.075
    flags = int(Qt.AlignCenter | Qt.TextWordWrap)
    while True:
        f = _font(px, bold)
        pad = px * (0.9 if style == "pensee" else 0.6)
        tail_h = 0 if style == "cadre" else px * (1.9 if style == "pensee" else 1.3)
        tw = width - 2 * pad - (px * 0.6 if style == "pensee" else 0)
        br = QFontMetricsF(f).boundingRect(QRectF(0, 0, tw, 100000), flags, text)
        body_h = br.height() + 2 * pad
        if body_h + tail_h <= max_h or px <= 9:
            return f, px, pad, tw, body_h, flags
        px *= 0.9


def bubble_tip_default(tail, style, width, body_h, px):
    """Pointe d'origine (choisie dans la liste), par rapport au coin haut-gauche de la bulle."""
    if style == "cadre":
        return None
    right, up = tail.endswith("droite"), tail.startswith("haut")
    if style == "pensee":
        x = width * (0.78 if right else 0.22) + px * 1.1 * (1 if right else -1)
        return x, (-px * 1.9 if up else body_h + px * 1.9)
    x = width * (0.72 if right else 0.28) + px * 1.1 * (1 if right else -1)
    return x, (-px * 1.3 if up else body_h + px * 1.3)


def bubble_render(text, width, max_h, s=1.0, style="bulle", tail="bas-gauche", bg="#FFFFFF", fg="#111111",
                  opacity=100, bold=True, tip=None):
    """Bulle de texte (style bande dessinee) de largeur width (pixels).
    tip (0.16.1) = bout de la pointe (x, y) par rapport au coin haut-gauche de la bulle, n'importe ou
    (None = pointe d'origine).
    Rend (image, x, y) : (x, y) = coin haut-gauche de la bulle dans l'image."""
    text = (text or "").strip() or "..."
    width = max(60, int(width))
    bgc = QColor(bg) if QColor(bg).isValid() else QColor("#FFFFFF")
    fgc = QColor(fg) if QColor(fg).isValid() else QColor("#111111")
    f, px, pad, tw, body_h, flags = _bubble_text(text, width, max_h, style, bold)
    if style == "cadre":
        tip = None
    elif tip is None:
        tip = bubble_tip_default(tail, style, width, body_h, px)
    lw = max(2.0, 3.0 * s)
    sh = max(2, int(4 * s))                     # petite ombre
    m = lw + sh + 2 + (px * 0.3 if style == "pensee" else 0)    # marge autour du bout de la pointe
    o = lw / 2 + 1
    # image = bulle + pointe
    x0, y0 = 0.0, 0.0
    x1, y1 = width + 2 * o + sh, body_h + 2 * o + sh
    if tip is not None:
        x0, y0 = min(x0, o + tip[0] - m), min(y0, o + tip[1] - m)
        x1, y1 = max(x1, o + tip[0] + m), max(y1, o + tip[1] + m)
    bx, by = o - x0, o - y0                     # coin de la bulle dans l'image
    img = QImage(int(x1 - x0) + 1, int(y1 - y0) + 1, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.1, min(1.0, opacity / 100.0)))
    body = QRectF(bx, by, width, body_h)
    c = body.center()
    path = QPainterPath()
    extra = []                                  # petits ronds de la pensee
    if style == "pensee":
        path.addEllipse(body)
        if tip is not None:
            t = QPointF(bx + tip[0], by + tip[1])
            dx, dy = t.x() - c.x(), t.y() - c.y()
            a, b = width / 2.0, body_h / 2.0
            k = (dx * dx / (a * a) + dy * dy / (b * b)) ** 0.5
            if k > 1.0:                         # la pointe est hors de la bulle
                e = QPointF(c.x() + dx / k, c.y() + dy / k)       # bord de l'ellipse vers la pointe
                r = px * 0.6
                dist = ((t.x() - e.x()) ** 2 + (t.y() - e.y()) ** 2) ** 0.5
                n = max(3, min(7, int(dist / (px * 1.6))))          # plus de ronds quand c'est loin
                for i in range(n):
                    q0 = min(0.3, r * 1.4 / max(1.0, dist))          # 1er rond tout pres de la bulle
                    q, rr = q0 + (1 - q0) * i / (n - 1), 1.0 - 0.6 * i / (n - 1)
                    extra.append((QPointF(e.x() + (t.x() - e.x()) * q, e.y() + (t.y() - e.y()) * q), r * rr))
    else:
        rad = min(body_h * 0.45, px * 1.1) if style == "bulle" else px * 0.35
        path.addRoundedRect(body, rad, rad)
        if tip is not None:
            t = QPointF(bx + tip[0], by + tip[1])
            # base de la pointe : dans la bulle, du cote de la pointe
            bxc = max(body.left() + rad, min(body.right() - rad, t.x()))
            byc = max(body.top() + rad * 0.5, min(body.bottom() - rad * 0.5, t.y()))
            base = QPointF((c.x() + bxc) / 2, (c.y() + byc) / 2)
            dx, dy = t.x() - base.x(), t.y() - base.y()
            d = max(1.0, (dx * dx + dy * dy) ** 0.5)
            half = px * 0.55
            nx, ny = -dy / d * half, dx / d * half
            tri = QPainterPath(QPointF(base.x() + nx, base.y() + ny))
            tri.lineTo(t)
            tri.lineTo(QPointF(base.x() - nx, base.y() - ny))
            tri.closeSubpath()
            path = path.united(tri)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawPath(path.translated(sh, sh))
    for cc, r in extra:
        p.drawEllipse(QPointF(cc.x() + sh, cc.y() + sh), r, r)
    p.setPen(QPen(fgc, lw))
    p.setBrush(bgc)
    p.drawPath(path)
    for cc, r in extra:
        p.drawEllipse(cc, r, r)
    p.setPen(fgc)
    p.setFont(f)
    off = px * 0.3 if style == "pensee" else 0
    p.drawText(QRectF(body.left() + pad + off, body.top() + pad, tw, body_h - 2 * pad), flags, text)
    p.end()
    return img, bx - o, by - o


def bubble_image(text, width, max_h, s=1.0, style="bulle", tail="bas-gauche", bg="#FFFFFF", fg="#111111",
                 opacity=100, bold=True, tip=None):
    return bubble_render(text, width, max_h, s, style, tail, bg, fg, opacity, bold, tip)[0]


def bubble_patch(cfg, W, H, band, s):
    """0.16.0 : bulle de texte posee sur la video (size = largeur en % de la video).
    Rend (patch, zone de la bulle (x, y, l, h), bout de la pointe (x, y) ou None).
    0.16.1 : cfg["tip"] = bout de la pointe par rapport au coin de la bulle, en fraction de la video
    (None = pointe d'origine, choisie dans la liste)."""
    text = (cfg.get("text") or "").strip()
    if not cfg.get("enabled") or not text:
        return None, None, None
    style = cfg.get("style", "bulle")
    bold = bool(cfg.get("bold", True))
    width = max(60, int(W * max(5, min(90, int(cfg.get("size", 30)))) / 100.0))
    max_h = int((H - band) * 0.85)
    px, body_h = _bubble_text(text, width, max_h, style, bold)[1::3]
    lw = max(2.0, 3.0 * s)
    sh = max(2, int(4 * s))
    o = lw / 2 + 1
    bw, bh = int(width + 2 * o + sh), int(body_h + 2 * o + sh)
    x, y = place(cfg.get("corner", "centre"), bw, bh, W, H, band, s, cfg.get("pos"))
    tip, tip_abs = None, None
    if style != "cadre":
        t = cfg.get("tip")
        tip = (float(t[0]) * W, float(t[1]) * H) if t else \
            bubble_tip_default(cfg.get("tail", "bas-gauche"), style, width, body_h, px)
        m = lw + sh + 2 + (px * 0.3 if style == "pensee" else 0)
        tip_abs = (max(m, min(W - m, x + o + tip[0])), max(m, min(H - band - m, y + o + tip[1])))
        tip = (tip_abs[0] - x - o, tip_abs[1] - y - o)
    img, ox, oy = bubble_render(text, width, max_h, s, style, cfg.get("tail", "bas-gauche"),
                                cfg.get("bg", "#FFFFFF"), cfg.get("fg", "#111111"), int(cfg.get("opacity", 100)),
                                bold, tip)
    return Patch(int(round(x - ox)), int(round(y - oy)), img), (x, y, bw, bh), tip_abs


# ------------------------------------------------------------------ icones meteo
def _sun(p, c, r):
    p.setPen(QPen(QColor(255, 200, 40), max(1.5, r * 0.12)))
    for k in range(8):
        a = k * math.pi / 4
        p.drawLine(QPointF(c.x() + math.cos(a) * r * 1.25, c.y() + math.sin(a) * r * 1.25),
                   QPointF(c.x() + math.cos(a) * r * 1.6, c.y() + math.sin(a) * r * 1.6))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(255, 200, 40))
    p.drawEllipse(c, r, r)


def _moon(p, c, r):
    path = QPainterPath()
    path.addEllipse(c, r, r)
    cut = QPainterPath()
    cut.addEllipse(QPointF(c.x() + r * 0.55, c.y() - r * 0.35), r, r)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(235, 230, 190))
    p.drawPath(path.subtracted(cut))


def _cloud(p, c, r, col=QColor(220, 228, 238)):
    p.setPen(Qt.NoPen)
    p.setBrush(col)
    p.drawEllipse(QPointF(c.x() - r * 0.55, c.y() + r * 0.15), r * 0.55, r * 0.55)
    p.drawEllipse(QPointF(c.x() + r * 0.05, c.y() - r * 0.2), r * 0.75, r * 0.75)
    p.drawEllipse(QPointF(c.x() + r * 0.7, c.y() + r * 0.2), r * 0.5, r * 0.5)
    p.drawRoundedRect(QRectF(c.x() - r * 1.1, c.y() + r * 0.1, r * 2.3, r * 0.6), r * 0.3, r * 0.3)


def draw_icon(p, kind, c, r):
    if kind == "soleil":
        _sun(p, c, r * 0.6)
    elif kind == "lune":
        _moon(p, c, r * 0.75)
    elif kind in ("soleil_nuage", "lune_nuage"):
        (_sun if kind == "soleil_nuage" else _moon)(p, QPointF(c.x() - r * 0.35, c.y() - r * 0.35), r * 0.45)
        _cloud(p, QPointF(c.x() + r * 0.15, c.y() + r * 0.2), r * 0.75)
    elif kind == "brouillard":
        p.setPen(QPen(QColor(200, 205, 215), max(2.0, r * 0.16)))
        for k in range(4):
            y = c.y() - r * 0.6 + k * r * 0.4
            p.drawLine(QPointF(c.x() - r * 0.9, y), QPointF(c.x() + r * 0.9, y))
    else:
        _cloud(p, QPointF(c.x(), c.y() - r * 0.2), r * 0.85,
               QColor(150, 158, 172) if kind in ("pluie", "orage") else QColor(220, 228, 238))
        if kind == "pluie":
            p.setPen(QPen(QColor(90, 170, 255), max(1.5, r * 0.12)))
            for k in range(3):
                x = c.x() - r * 0.5 + k * r * 0.5
                p.drawLine(QPointF(x, c.y() + r * 0.55), QPointF(x - r * 0.15, c.y() + r * 0.95))
        elif kind == "neige":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            for k in range(3):
                p.drawEllipse(QPointF(c.x() - r * 0.5 + k * r * 0.5, c.y() + r * 0.75), r * 0.11, r * 0.11)
        elif kind == "orage":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 210, 40))
            bolt = QPainterPath(QPointF(c.x() + r * 0.1, c.y() + r * 0.3))
            for dx, dy in ((-0.3, 0.75), (0.0, 0.75), (-0.2, 1.15), (0.3, 0.6), (0.02, 0.6), (0.2, 0.3)):
                bolt.lineTo(QPointF(c.x() + r * dx, c.y() + r * dy))
            p.drawPath(bolt)


def weather_patch(data, show, corner, W, H, band, s, pos=None, scale=1.0, opacity=100, text_color=""):
    """Encadre meteo : icone a gauche ; a droite le lieu, la temperature en grand, les details.
    text_color (0.15.0) : couleur choisie pour l'ecriture (vide = couleurs d'origine)."""
    if not data:
        return None
    s_pos = s
    s = s * max(0.4, min(3.0, scale))
    from PySide6.QtGui import QFontMetricsF
    from .weather import wind_dir
    f_place, f_temp, f_info = _font(19 * s, True), _font(46 * s, True), _font(17 * s)
    temp = "%d °C" % round(data["temp"]) if show.get("temp", True) and data.get("temp") is not None else ""
    parts = []
    if show.get("sky", True) and data.get("text"):
        parts.append(data["text"])
    if show.get("wind", True) and data.get("wind") is not None:
        parts.append(tr("Vent %s %d km/h") % (wind_dir(data.get("wind_dir") or 0), round(data["wind"])))
    if show.get("pressure", True) and data.get("pressure") is not None:
        parts.append("%d hPa" % round(data["pressure"]))
    if show.get("humidity", False) and data.get("humidity") is not None:
        parts.append(tr("Humidité %d %%") % round(data["humidity"]))
    line = "  ·  ".join(parts)
    place_txt = data.get("place", "")
    pad = 16 * s
    h_place, h_temp, h_info = 26 * s, (52 * s if temp else 0), (28 * s if line else 0)
    icon_w = 84 * s if show.get("sky", True) else 0
    text_w = max(QFontMetricsF(f_place).horizontalAdvance(place_txt),
                 QFontMetricsF(f_temp).horizontalAdvance(temp) if temp else 0,
                 QFontMetricsF(f_info).horizontalAdvance(line) if line else 0)
    bw = int(pad + icon_w + text_w + pad + 4)
    bh = int(pad * 0.7 + h_place + h_temp + h_info + pad * 0.7)
    img = QImage(bw, bh, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(10, 16, 24, int(255 * max(0.3, min(1.0, opacity / 100.0)))))
    p.drawRoundedRect(QRectF(0, 0, bw, bh), 10 * s, 10 * s)
    if show.get("sky", True):
        draw_icon(p, data.get("icon", "nuage"), QPointF(pad + 36 * s, bh / 2), 32 * s)
    x = pad + icon_w
    y = pad * 0.7
    if text_color and QColor(text_color).isValid():
        c_temp = QColor(text_color)
        c_place, c_info = QColor(c_temp), QColor(c_temp)
        c_place.setAlpha(225)                 # lieu et details un peu plus doux que la temperature
        c_info.setAlpha(215)
    else:
        c_place, c_temp, c_info = QColor(170, 205, 235), QColor(255, 255, 255), QColor(200, 210, 222)
    p.setFont(f_place)
    p.setPen(c_place)
    p.drawText(QRectF(x, y, text_w + 4, h_place), Qt.AlignLeft | Qt.AlignVCenter, place_txt)
    y += h_place
    if temp:
        p.setFont(f_temp)
        p.setPen(c_temp)
        p.drawText(QRectF(x, y, text_w + 4, h_temp), Qt.AlignLeft | Qt.AlignVCenter, temp)
        y += h_temp
    if line:
        p.setFont(f_info)
        p.setPen(c_info)
        p.drawText(QRectF(x, y, text_w + 4, h_info), Qt.AlignLeft | Qt.AlignVCenter, line)
    p.end()
    px, py = place(corner, bw, bh, W, H, band, s_pos, pos)
    return Patch(int(px), int(py), img)


class Slideshow:
    """Fait defiler les images d'un dossier."""

    def __init__(self):
        self.folder = None
        self.files = []
        self.scan_time = 0
        self.index = 0
        self.changed = 0

    def current(self, folder, interval):
        now = time.time()
        if folder != self.folder or now - self.scan_time > 30:     # nouveau dossier, ou rescan
            if folder != self.folder:
                self.index, self.changed = 0, now
            self.folder, self.scan_time = folder, now
            try:
                self.files = sorted(os.path.join(folder, f) for f in os.listdir(folder)
                                    if f.lower().endswith(IMG_EXT))
            except OSError:
                self.files = []
        if not self.files:
            return None
        if now - self.changed >= max(2, interval):
            self.index = (self.index + 1) % len(self.files)
            self.changed = now
        return self.files[self.index % len(self.files)]


def qimage_to_bgr(img):
    """QImage -> tableau BGR (accepte les chemins avec accents, contrairement a cv2.imread)."""
    img = img.convertToFormat(QImage.Format_RGB888)
    w, h = img.width(), img.height()
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, :w * 3].reshape(h, w, 3)
    return np.ascontiguousarray(arr[:, :, ::-1])


def _fit_font(p, text, px, max_w, bold):
    """Police la plus grande possible (au plus px) pour que le texte tienne dans max_w."""
    px = max(8.0, px)
    while px > 8:
        f = _font(px, bold)
        p.setFont(f)
        if p.fontMetrics().horizontalAdvance(text) <= max_w:
            return f
        px *= 0.92
    return _font(8, bold)


PAUSE_TEXT1 = tr("Je reviens dans quelques minutes")
PAUSE_TEXT2 = tr("73 et merci de votre patience")


def pause_frame(picture, callsign, W, H, call_color=None, locator="", area=None,
                text1=PAUSE_TEXT1, text2=PAUSE_TEXT2):
    """Ecran de pause, entierement dans la zone libre area = (haut, bas) (au-dessus du bandeau des
    postes et hors de la meteo) : le logo ou l'image de la station (picture), sinon son indicatif
    en grand avec le locator ; dessous les deux lignes de texte (vides = pas de texte)."""
    y0, y1 = area or (0, H)
    y0, y1 = max(0, int(y0)), min(H, int(y1))
    if y1 - y0 < H * 0.2:
        y0, y1 = 0, H
    Z = y1 - y0
    out = QImage(W, H, QImage.Format_RGB888)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    g = QRadialGradient(QPointF(W / 2, y0 + Z * 0.4), W * 0.65)
    g.setColorAt(0, QColor(20, 60, 140))
    g.setColorAt(0.55, QColor(8, 22, 58))
    g.setColorAt(1, QColor(3, 8, 22))
    p.fillRect(0, 0, W, H, g)
    mw = W * 0.9
    text1, text2 = (text1 or "").strip(), (text2 or "").strip()
    h_title = Z * 0.11 if text1 else 0
    h_sub = Z * 0.07 if text2 else 0
    gaps = Z * (0.05 + 0.05 + (0.04 if text1 or text2 else 0) + (0.01 if text1 and text2 else 0))
    h_pic = Z - h_title - h_sub - gaps
    y = y0 + Z * 0.05
    img = load_qimage(picture)
    if img is not None:
        sc = img.scaled(int(mw), int(h_pic), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        cx, cy = W / 2, y + h_pic / 2
        r = max(sc.width(), sc.height()) * 0.58
        p.setPen(Qt.NoPen)
        gl = QRadialGradient(QPointF(cx, cy), r)
        gl.setColorAt(0.75, QColor(60, 150, 255, 70))
        gl.setColorAt(1, QColor(60, 150, 255, 0))
        p.setBrush(gl)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.drawImage(int(cx - sc.width() / 2), int(cy - sc.height() / 2), sc)
    else:
        h_call = h_pic * (0.72 if locator else 1.0)
        p.setPen(call_color or QColor(61, 220, 151))
        _fit_font(p, callsign, h_call * 0.8, mw, True)
        p.drawText(QRectF(0, y, W, h_call), Qt.AlignCenter, callsign)
        if locator:
            p.setPen(QColor(150, 160, 175))
            _fit_font(p, locator, (h_pic - h_call) * 0.6, mw, True)
            p.drawText(QRectF(0, y + h_call, W, h_pic - h_call), Qt.AlignCenter, locator)
    y += h_pic + Z * 0.04
    if text1:
        p.setPen(QColor(255, 255, 255))
        _fit_font(p, text1, h_title * 0.78, mw, True)
        p.drawText(QRectF(0, y, W, h_title), Qt.AlignCenter, text1)
        y += h_title + Z * 0.01
    if text2:
        p.setPen(QColor(255, 205, 60))
        _fit_font(p, text2, h_sub * 0.75, mw, False)
        p.drawText(QRectF(0, y, W, h_sub), Qt.AlignCenter, text2)
    p.end()
    arr = np.frombuffer(out.constBits(), np.uint8).reshape(H, out.bytesPerLine())[:, :W * 3].reshape(H, W, 3)
    return np.ascontiguousarray(arr[:, :, ::-1])      # RGB -> BGR


# ---------------------------------------------------------------- 0.9.0 : bandeau defilant
TICKER_SPEEDS = {"lent": 70, "normal": 120, "rapide": 190}     # pixels par seconde en 1080p
TICKER_SEP = "   ◆   "


def ticker_messages(tc):
    """Messages a afficher : [(texte, couleur)] (cases cochees et texte non vide)."""
    out = []
    for m in tc.get("messages", []):
        t = str(m.get("text", "")).strip()
        if t and m.get("on", True):
            out.append((t, m.get("color") or "#FFFFFF"))
    return out


class _Slice:
    """Morceau du ruban defilant, pose comme un Patch (memes champs x, y, src, inv)."""
    __slots__ = ("x", "y", "src", "inv")

    def __init__(self, x, y, src, inv):
        self.x, self.y, self.src, self.inv = x, y, src, inv

    blend = Patch.blend


class Ticker:
    """Bandeau de texte qui defile de droite a gauche, chaque message avec sa couleur.
    Le ruban est dessine une seule fois ; chaque image n'en decoupe que la partie visible."""

    def __init__(self):
        self.key = None
        self.strip = None          # (src, inv) du ruban repete, largeur >= periode + W
        self.period = 1
        self.h = 0
        self.t0 = time.monotonic()

    def _build(self, tc, W, s):
        msgs = ticker_messages(tc)
        px = max(12, int(int(tc.get("size", 34)) * s))
        self.h = int(px * 1.55)
        bg = QColor(tc.get("bg") or "#101820")
        bg.setAlpha(int(255 * max(0, min(100, int(tc.get("opacity", 80)))) / 100))
        font = _font(px, bool(tc.get("bold", True)))
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(font)
        sep_col = QColor(tc.get("sep_color") or "#3DDC97")
        parts = []
        for t, c in msgs:
            parts.append((t, QColor(c)))
            parts.append((TICKER_SEP, sep_col))
        period = max(1, sum(fm.horizontalAdvance(t) for t, _ in parts))
        reps = 1 + (W + period - 1) // period
        img = QImage(period * reps, self.h, QImage.Format_RGBA8888_Premultiplied)
        img.fill(bg)
        p = QPainter(img)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setFont(font)
        base = (self.h + fm.ascent() - fm.descent()) // 2
        x = 0
        for _ in range(reps):
            for t, c in parts:
                p.setPen(c)
                p.drawText(x, base, t)
                x += fm.horizontalAdvance(t)
        # filet fin en haut du bandeau, couleur du separateur
        p.fillRect(0, 0, img.width(), max(1, int(2 * s)), sep_col)
        p.end()
        whole = Patch(0, 0, img)
        self.strip = (whole.src, whole.inv)
        self.period = period

    def patch(self, tc, W, H, band, s, now=None):
        """Morceau visible a cet instant (ou None si rien a afficher)."""
        if not tc.get("enabled") or not ticker_messages(tc):
            return None
        key = (str(tc.get("messages")), tc.get("size"), tc.get("bg"), tc.get("opacity"), tc.get("bold"),
               tc.get("sep_color"), W, round(s, 3))
        if key != self.key:
            self.key = key
            self._build(tc, W, s)
        now = time.monotonic() if now is None else now
        speed = TICKER_SPEEDS.get(tc.get("speed", "normal"), 120) * s
        off = int((now - self.t0) * speed) % self.period
        y = 0 if tc.get("position") == "haut" else max(0, H - band - self.h)
        src, inv = self.strip
        return _Slice(0, y, src[:, off:off + W], inv[:, off:off + W])


# ------------------------------------------------------------------ 0.18.0 : horloge UTC
def clock_lines(hc, now=None, place_name=""):
    """Textes de l'horloge : [(heure, etiquette)...] ; 1re ligne = UTC, puis heure locale et date."""
    now = time.time() if now is None else now
    fmt = "%H:%M:%S" if hc.get("seconds") else "%H:%M"
    u = time.gmtime(now)
    lines = [(time.strftime(fmt, u), "UTC")]
    if hc.get("local", True):
        lab = (hc.get("local_label") or "").strip() or (place_name or "").strip() or tr("locale")
        lines.append((time.strftime(fmt, time.localtime(now)), lab))
    if hc.get("date"):
        lines.append((time.strftime("%d/%m/%Y", u), ""))
    return lines


def _fixed_width(fm, txt):
    """Largeur du texte quand chaque chiffre prend la meme place (l'heure ne bouge pas en changeant)."""
    dw = max(fm.horizontalAdvance(str(d)) for d in range(10))
    return sum(dw if c.isdigit() else fm.horizontalAdvance(c) for c in txt)


def _fixed_draw(p, fm, x, base, txt):
    dw = max(fm.horizontalAdvance(str(d)) for d in range(10))
    for c in txt:
        cw = dw if c.isdigit() else fm.horizontalAdvance(c)
        p.drawText(QPointF(x + (cw - fm.horizontalAdvance(c)) / 2, base), c)
        x += cw


def clock_image(hc, width, now=None, place_name="", s=1.0):
    """0.18.0 : horloge posee sur la video, large de width pixels (le texte suit la largeur).
    Les chiffres gardent la meme place : l'horloge ne tremble pas quand l'heure change."""
    from PySide6.QtGui import QFontMetricsF
    lines = clock_lines(hc, now, place_name)
    family = hc.get("font") or "Segoe UI"
    bold = bool(hc.get("bold", True))

    def font(px, b=bold):
        f = QFont(family)
        f.setPixelSize(max(6, int(round(px))))
        f.setBold(b)
        f.setStyleHint(QFont.SansSerif)
        return f
    # mise en page a 100 px, puis mise a l'echelle de la largeur voulue
    ref = 100.0
    rows = []                                    # (taille du chiffre, taille de l'etiquette)
    for i, (txt, lab) in enumerate(lines):
        if i == 0:
            rows.append((ref, ref * 0.42))
        elif lab:
            rows.append((ref * 0.5, ref * 0.36))
        else:
            rows.append((ref * 0.4, 0))
    def row_w(i, k):
        txt, lab = lines[i]
        big, small = rows[i]
        w = _fixed_width(QFontMetricsF(font(big * k)), txt)
        if lab:
            w += QFontMetricsF(font(small * k)).horizontalAdvance(" " + lab)
        return w
    pad = ref * 0.22 if hc.get("box", True) else ref * 0.06
    ref_w = max(row_w(i, 1.0) for i in range(len(lines))) + 2 * pad
    k = max(0.05, width / ref_w)
    pad *= k
    widths = [row_w(i, k) for i in range(len(lines))]
    heights = [QFontMetricsF(font(rows[i][0] * k)).height() * (0.92 if i == 0 else 0.98)
               for i in range(len(lines))]
    gap = ref * 0.02 * k
    w = int(math.ceil(max(widths) + 2 * pad))
    h = int(math.ceil(sum(heights) + gap * (len(lines) - 1) + 2 * pad * 0.6))
    img = QImage(max(8, w), max(8, h), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.1, min(1.0, int(hc.get("opacity", 100)) / 100.0)))
    fg = QColor(hc.get("fg") or "#FFFFFF")
    if hc.get("box", True):
        bg = QColor(hc.get("bg") or "#101820")
        bg.setAlpha(215)
        p.setPen(QPen(QColor(fg.red(), fg.green(), fg.blue(), 70), max(1.0, 1.5 * s)))
        p.setBrush(bg)
        r = min(h, w) * 0.16
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)
    dim = QColor(fg)
    dim.setAlpha(190)
    y = pad * 0.6
    for i, (txt, lab) in enumerate(lines):
        big, small = rows[i]
        fb = font(big * k)
        fm = QFontMetricsF(fb)
        base = y + fm.ascent() * (0.96 if i == 0 else 1.0)
        x = (w - widths[i]) / 2
        shadow = not hc.get("box", True)
        p.setFont(fb)
        if shadow:                               # sans fond : ombre pour rester lisible sur l'image
            p.setPen(QColor(0, 0, 0, 170))
            _fixed_draw(p, fm, x + 2 * s, base + 2 * s, txt)
        p.setPen(fg if i == 0 else dim)
        _fixed_draw(p, fm, x, base, txt)
        if lab:
            fs = font(small * k)
            lx = x + widths[i] - QFontMetricsF(fs).horizontalAdvance(" " + lab)
            if shadow:
                p.setFont(fs)
                p.setPen(QColor(0, 0, 0, 170))
                p.drawText(QPointF(lx + 2 * s, base + 2 * s), " " + lab)
            p.setFont(fs)
            p.setPen(dim)
            p.drawText(QPointF(lx, base), " " + lab)
        y += heights[i] + gap
    p.end()
    return img


def clock_patch(hc, W, H, band, s, now=None, place_name=""):
    """Patch de l'horloge placee dans son coin (ou la ou elle a ete posee a la souris)."""
    width = max(40, int(W * max(4, min(60, int(hc.get("size", 14)))) / 100))
    img = clock_image(hc, width, now, place_name, s)
    x, y = place(hc.get("corner", "bas-droite"), img.width(), img.height(), W, H, band, s, hc.get("pos"))
    return Patch(int(x), int(y), img)


# ------------------------------------------------------------------ 0.19.0 : decodeur morse (CW)
MORSE_COLS = 30          # caracteres par ligne (la taille du texte suit la largeur choisie)


def morse_rows(text, cols, lines):
    """Dernieres lignes du texte decode, coupees entre les mots quand c'est possible."""
    words = " ".join((text or "").split(" ")).split(" ")
    rows, cur = [], ""
    for w in words:
        while len(w) > cols:                      # mot trop long (bruit) : coupe net
            if cur:
                rows.append(cur)
                cur = ""
            rows.append(w[:cols])
            w = w[cols:]
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= cols:
            cur += " " + w
        else:
            rows.append(cur)
            cur = w
    rows.append(cur)
    rows = rows[-lines:]
    return [""] * (lines - len(rows)) + rows


def morse_image(mc, width, text, wpm=0.0, s=1.0, live=False, text_width=None, spectrum=None, freq=0.0,
                info=None):
    """0.19.0 : encadre du texte morse decode (police a chasse fixe, lignes du bas = les plus recentes).
    text_width : largeur qui donne la taille du texte (MORSE_COLS caracteres) quand la bande est plus large
    que ca (toute la largeur de l'image) : la taille ne change pas, il tient juste plus de lettres."""
    from PySide6.QtGui import QFontMetricsF
    lines = max(1, min(6, int(mc.get("lines", 1))))
    panel = info is not None                      # « comme la fenetre du decodeur » : note, signal, spectre
    if panel:
        lines = max(3, lines)
    f = QFont("Consolas")
    f.setStyleHint(QFont.Monospace)
    f.setBold(True)
    f.setPixelSize(100)
    fm = QFontMetricsF(f)
    pad_ref = 30.0 if mc.get("box", True) else 6.0
    k = max(0.03, (text_width or width) / (fm.horizontalAdvance("M") * MORSE_COLS + 2 * pad_ref))
    f.setPixelSize(max(6, int(100 * k)))
    fm = QFontMetricsF(f)
    pad = pad_ref * k
    cols = max(4, int((width - 2 * pad) / max(1.0, fm.horizontalAdvance("M"))))
    head = mc.get("wpm", True)
    fh = QFont("Segoe UI")
    fh.setBold(True)
    fh.setPixelSize(max(6, int(55 * k)))
    fmh = QFontMetricsF(fh)
    lab = "CW" + ("  %d Hz" % info[0] if panel else "") + ("  %d WPM" % round(wpm) if wpm >= 4 else "")
    # une seule ligne et toute la largeur : « CW 23 WPM » a gauche du texte, pas au-dessus (bande basse)
    head = head or panel
    inline = head and lines == 1 and text_width is not None
    head_w = fmh.horizontalAdvance(lab + "  ") + fmh.ascent() * 0.7 if inline else 0
    if inline:
        cols = max(4, int((width - 2 * pad - head_w) / max(1.0, fm.horizontalAdvance("M"))))
    head_h = fmh.height() * 1.05 if head and not inline else 0
    lh = fm.height()
    spec_h = lh * (2.4 if panel else 1.5) if (mc.get("spectrum") or panel) else 0   # spectre (option)
    w = int(math.ceil(width))
    h = int(math.ceil(head_h + spec_h + lh * lines + 2 * pad * 0.6))
    img = QImage(max(8, w), max(8, h), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.1, min(1.0, int(mc.get("opacity", 100)) / 100.0)))
    fg = QColor(mc.get("fg") or "#FFD24A")
    if mc.get("box", True):
        bg = QColor(mc.get("bg") or "#101820")
        bg.setAlpha(215)
        p.setPen(QPen(QColor(fg.red(), fg.green(), fg.blue(), 70), max(1.0, 1.5 * s)))
        p.setBrush(bg)
        r = min(h, w) * 0.10
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)
    shadow = not mc.get("box", True)
    y = pad * 0.6
    dim = QColor(fg)
    dim.setAlpha(170)

    def draw_head(x, base):
        p.setFont(fh)
        if shadow:
            p.setPen(QColor(0, 0, 0, 170))
            p.drawText(QPointF(x + 2 * s, base + 2 * s), lab)
        p.setPen(dim)
        p.drawText(QPointF(x, base), lab)
        if live:                                  # petit rond : signal en cours de reception
            rr = fmh.ascent() * 0.32
            cx = x + fmh.horizontalAdvance(lab) + rr * 2.2
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3DDC97"))
            p.drawEllipse(QPointF(cx, base - fmh.ascent() * 0.38), rr, rr)
    if head and not inline:
        draw_head(pad, y + fmh.ascent())
        if panel:                                 # barre du signal (comme dans la fenetre), a droite
            bw, bh = w * 0.3, fmh.ascent() * 0.7
            br = QRectF(w - pad - bw, y + (fmh.ascent() - bh) / 2 + fmh.descent() * 0.3, bw, bh)
            p.setPen(QPen(QColor(fg.red(), fg.green(), fg.blue(), 90), max(1.0, s)))
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawRect(br)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#3DDC97") if info[2] else QColor(150, 150, 150))
            p.drawRect(QRectF(br.left(), br.top(), br.width() * info[1] / 40.0, br.height()))
            p.setFont(fh)
            p.setPen(dim)
            p.drawText(QPointF(br.left() - fmh.horizontalAdvance("40 dB  "), y + fmh.ascent()), "%d dB" % info[1])
        y += head_h
    if spec_h:
        _draw_spectrum(p, QRectF(pad, y + lh * 0.1, w - 2 * pad, spec_h - lh * 0.25), spectrum, freq, fg, s)
        y += spec_h
    if inline:                                    # etiquette centree sur la ligne de texte
        draw_head(pad, y + (lh + fmh.ascent() - fmh.descent()) / 2 - fm.descent() / 2)
    p.setFont(f)
    x0 = pad + head_w
    for row in morse_rows(text, cols, lines):
        base = y + fm.ascent()
        if shadow:
            p.setPen(QColor(0, 0, 0, 170))
            p.drawText(QPointF(x0 + 2 * s, base + 2 * s), row)
        p.setPen(fg)
        p.drawText(QPointF(x0, base), row)
        y += lh
    p.end()
    return img


def _draw_spectrum(p, r, spectrum, freq, fg, s):
    """0.19.0 : spectre 300-1500 Hz (comme dans la fenetre du decodeur), trait a la note decodee."""
    from PySide6.QtGui import QPolygonF
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawRoundedRect(r, 4 * s, 4 * s)
    lo, hi = 300.0, 1500.0

    def x(f):
        return r.left() + (f - lo) / (hi - lo) * r.width()
    if spectrum is not None and len(spectrum[0]):
        fr, db = spectrum
        top = float(np.max(db))
        poly = QPolygonF()
        poly.append(QPointF(r.left(), r.bottom()))
        for f, v in zip(fr, db):
            k = max(0.0, min(1.0, (v - (top - 50)) / 50.0))
            poly.append(QPointF(x(f), r.bottom() - k * r.height()))
        poly.append(QPointF(r.right(), r.bottom()))
        p.setPen(QPen(QColor(90, 180, 255, 230), max(1.0, 1.2 * s)))
        p.setBrush(QColor(90, 180, 255, 80))
        p.drawPolygon(poly)
    if freq:
        p.setPen(QPen(QColor("#3DDC97"), max(1.5, 2 * s)))
        p.drawLine(QPointF(x(freq), r.top()), QPointF(x(freq), r.bottom()))
    p.restore()


def morse_patch(mc, W, H, band, s, text, wpm=0.0, live=False, spectrum=None, freq=0.0, info=None):
    """Patch du texte morse place dans son coin (ou la ou il a ete pose a la souris).
    Toute la largeur : bande d'un bord a l'autre, size = taille du texte."""
    text_w = max(60, int(W * max(10, min(90, int(mc.get("size", 45)))) / 100))
    if info is not None:                          # fenetre du decodeur sur la video
        img = morse_image(mc, text_w, text, wpm, s, live, spectrum=spectrum, freq=freq, info=info)
        x, y = place(mc.get("corner", "bas-gauche"), img.width(), img.height(), W, H, band, s, mc.get("pos"))
        return Patch(int(x), int(y), img)
    if mc.get("full", True):
        m = int(12 * s)
        img = morse_image(mc, W - 2 * m, text, wpm, s, live, text_width=text_w, spectrum=spectrum, freq=freq)
        _, y = place(mc.get("corner", "bas-gauche"), img.width(), img.height(), W, H, band, s, mc.get("pos"))
        return Patch(m, int(y), img)
    img = morse_image(mc, text_w, text, wpm, s, live, spectrum=spectrum, freq=freq)
    x, y = place(mc.get("corner", "bas-gauche"), img.width(), img.height(), W, H, band, s, mc.get("pos"))
    return Patch(int(x), int(y), img)


def panel_patch(mc, W, H, band, s, qimg):
    """0.19.0 : la fenetre du decodeur (copie de l'ecran) posee sur la video, large de size % de l'image."""
    width = max(80, int(W * max(10, min(90, int(mc.get("size", 45)))) / 100))
    height = max(20, int(qimg.height() * width / max(1, qimg.width())))
    height = min(height, max(20, H - band - 10))
    img = qimg.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    op = int(mc.get("opacity", 100))
    if op < 100:
        out = QImage(img.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setOpacity(max(0.1, op / 100.0))
        p.drawImage(0, 0, img)
        p.end()
        img = out
    x, y = place(mc.get("corner", "bas-gauche"), img.width(), img.height(), W, H, band, s, mc.get("pos"))
    return Patch(int(x), int(y), img)


# ------------------------------------------------------------------ 0.22.0 : message du tchat Twitch
def _wrap(text, font, width):
    """Texte coupe entre les mots (ou dans un mot trop long) -> (QTextLayout, hauteur)."""
    from PySide6.QtGui import QTextLayout, QTextOption
    lay = QTextLayout(text, font)
    opt = QTextOption()
    opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    lay.setTextOption(opt)
    lay.beginLayout()
    y = 0.0
    while True:
        line = lay.createLine()
        if not line.isValid():
            break
        line.setLineWidth(width)
        line.setPosition(QPointF(0, y))
        y += line.height()
    lay.endLayout()
    return lay, y


def chat_patch(c, W, H, band, s, name, color, text):
    """Message du tchat : pseudo dans sa couleur, texte en dessous ; size = largeur en % de la video.
    Un message tres long est ecrit plus petit pour ne pas couvrir l'image."""
    from .theme import ensure_contrast
    bg = "#101820"
    width = max(80, int(W * max(10, min(90, int(c.get("size", 55)))) / 100))
    px = width * 0.036
    max_h = (H - band) * 0.5
    while True:
        bar, pad = max(3.0, px * 0.4), px * 0.8
        tw = width - bar - 2 * pad
        head, hh = _wrap(name, _font(px * 1.05, True), tw)
        body, bh = _wrap(text, _font(px, True), tw)
        h = hh + bh + px * 0.25 + 2 * pad
        if h <= max_h or px <= 8:
            break
        px *= 0.93
    img = QImage(width, int(h) + 1, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.1, min(1.0, int(c.get("opacity", 100)) / 100.0)))
    box = QColor(bg)
    box.setAlpha(225)
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, img.width(), img.height()), px * 0.45, px * 0.45)
    p.setClipPath(shape)
    p.fillRect(img.rect(), box)
    p.fillRect(QRectF(0, 0, bar, img.height()), QColor("#9146FF"))
    p.setPen(QColor(ensure_contrast(color or "#B98CFF", bg, 4.5)))
    head.draw(p, QPointF(bar + pad, pad))
    p.setPen(QColor("#FFFFFF"))
    body.draw(p, QPointF(bar + pad, pad + hh + px * 0.25))
    p.end()
    x, y = place(c.get("corner", "bas-gauche"), img.width(), img.height(), W, H, band, s, c.get("pos"))
    return Patch(int(x), int(y), img)
