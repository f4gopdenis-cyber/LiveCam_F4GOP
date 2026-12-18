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
                  "bulle": "centre"}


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


def bubble_image(text, width, max_h, s=1.0, style="bulle", tail="bas-gauche", bg="#FFFFFF", fg="#111111",
                 opacity=100, bold=True):
    """Bulle de texte (style bande dessinee) de largeur width (pixels) : le texte va a la ligne tout seul,
    la police suit la largeur de la bulle (on l'agrandit en tirant son coin)."""
    from PySide6.QtGui import QFontMetricsF
    text = (text or "").strip() or "..."
    width = max(60, int(width))
    bgc = QColor(bg) if QColor(bg).isValid() else QColor("#FFFFFF")
    fgc = QColor(fg) if QColor(fg).isValid() else QColor("#111111")
    has_tail = style != "cadre"
    up = tail.startswith("haut")
    right = tail.endswith("droite")
    px = width * 0.075
    flags = int(Qt.AlignCenter | Qt.TextWordWrap)
    while True:                                 # police plus petite si le texte est trop long
        f = _font(px, bold)
        pad = px * (0.9 if style == "pensee" else 0.6)
        tail_h = px * (1.9 if style == "pensee" else 1.3) if has_tail else 0
        tw = width - 2 * pad - (px * 0.6 if style == "pensee" else 0)
        br = QFontMetricsF(f).boundingRect(QRectF(0, 0, tw, 100000), flags, text)
        body_h = br.height() + 2 * pad
        if body_h + tail_h <= max_h or px <= 9:
            break
        px *= 0.9
    lw = max(2.0, 3.0 * s)
    sh = max(2, int(4 * s))                     # petite ombre
    W, H = int(width + lw + sh + 2), int(body_h + tail_h + lw + sh + 2)
    img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setOpacity(max(0.1, min(1.0, opacity / 100.0)))
    o = lw / 2 + 1
    by = o + (tail_h if up else 0)
    body = QRectF(o, by, width, body_h)
    path = QPainterPath()
    extra = []                                  # petits ronds de la pensee
    if style == "pensee":
        path.addEllipse(body)
        r = px * 0.6
        x0 = body.left() + width * (0.78 if right else 0.22)
        for k, (dx, rr) in enumerate(((0.0, 1.0), (0.45, 0.65), (0.8, 0.4))):
            cx = x0 + (dx * px * 1.4) * (1 if right else -1)
            cy = (body.top() - r * 0.2 - k * tail_h * 0.33 - rr * r) if up else \
                (body.bottom() + r * 0.2 + k * tail_h * 0.33 + rr * r)
            extra.append((QPointF(cx, cy), r * rr))
    else:
        rad = min(body_h * 0.45, px * 1.1) if style == "bulle" else px * 0.35
        path.addRoundedRect(body, rad, rad)
        if has_tail:
            base_x = body.left() + width * (0.72 if right else 0.28)
            half = px * 0.55
            tip_x = base_x + px * 1.1 * (1 if right else -1)
            if up:
                y_base, y_tip = body.top() + lw, o
            else:
                y_base, y_tip = body.bottom() - lw, body.bottom() + tail_h
            tri = QPainterPath(QPointF(base_x - half, y_base))
            tri.lineTo(QPointF(tip_x, y_tip))
            tri.lineTo(QPointF(base_x + half, y_base))
            tri.closeSubpath()
            path = path.united(tri)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 90))
    p.drawPath(path.translated(sh, sh))
    for c, r in extra:
        p.drawEllipse(QPointF(c.x() + sh, c.y() + sh), r, r)
    p.setPen(QPen(fgc, lw))
    p.setBrush(bgc)
    p.drawPath(path)
    for c, r in extra:
        p.drawEllipse(c, r, r)
    p.setPen(fgc)
    p.setFont(f)
    off = px * 0.3 if style == "pensee" else 0
    p.drawText(QRectF(body.left() + pad + off, body.top() + pad, tw, body_h - 2 * pad), flags, text)
    p.end()
    return img


def bubble_patch(cfg, W, H, band, s):
    """0.16.0 : bulle de texte posee sur la video (size = largeur en % de la video)."""
    if not cfg.get("enabled") or not (cfg.get("text") or "").strip():
        return None
    width = W * max(5, min(90, int(cfg.get("size", 30)))) / 100.0
    img = bubble_image(cfg.get("text", ""), width, int((H - band) * 0.85), s, cfg.get("style", "bulle"),
                       cfg.get("tail", "bas-gauche"), cfg.get("bg", "#FFFFFF"), cfg.get("fg", "#111111"),
                       int(cfg.get("opacity", 100)), bool(cfg.get("bold", True)))
    x, y = place(cfg.get("corner", "centre"), img.width(), img.height(), W, H, band, s, cfg.get("pos"))
    return Patch(int(x), int(y), img)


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
