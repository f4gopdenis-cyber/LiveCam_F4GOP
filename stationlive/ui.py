# -*- coding: utf-8 -*-
"""Fenetre principale et fenetre de reglages."""
import html
import os
import sys
import threading
import time

import numpy as np

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QColor, QCursor, QFont, QImage, QMouseEvent, QPainter, QPen, QPixmap, QTextCursor, QTextDocument, QTextOption
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QRadioButton, QScrollArea, QSlider, QSpinBox, QStackedWidget,
                               QStyledItemDelegate, QTabWidget,
                               QVBoxLayout, QWidget, QColorDialog, QFileDialog, QDoubleSpinBox, QToolTip)

from . import audio as audio_mod
from .cat import BAUDS
from . import rigs
from .config import APP_NAME, SCENES, VERSION, config_path, log_exception, save_config
from .core import Station, ZOOM_MAX, ZOOM_MIN, zoom_center, zoom_value
from .devices import list_cameras, list_monitors
from .encoder import ENCODER_NAMES
from .meter import METER_H, RigPanel
from .extras import BUBBLE_STYLES, BUBBLE_TAILS, CORNERS, DEFAULT_CORNER, IMG_EXT
from . import cadres, emotes, morse
from . import weather as weather_mod
from . import updater
from . import antenne, retour, tchat, twitch
from . import i18n
from .i18n import tr
from .theme import (CUSTOM, STREAM_BAND_BG, THEMES, apply_theme, band_color, best_text, ensure_contrast, freq_color,
                    system_colors, theme_colors)

try:
    import serial.tools.list_ports as list_ports
except ImportError:
    list_ports = None

RESOLUTIONS = ["854x480", "1280x720", "1920x1080"]
CAM_RES = ["640x480", "1280x720", "1920x1080"]
X264_PRESETS = ["ultrafast", "superfast", "veryfast", "faster", "fast", "medium"]


WINDOWS = sys.platform == "win32"
PANEL_W, PANEL_RETOUR_W = 366, 450            # colonne des commandes ; plus large avec le retour Twitch


def fill_com_ports(combo, current):
    """Ports presents en premier (avec leur description), puis COM1 a COM99,
    meme non detectes (poste eteint, cable debranche, port virtuel)."""
    present = []
    if list_ports:
        try:
            present = sorted(list_ports.comports(), key=lambda p: (len(p.device), p.device))
        except Exception:
            present = []
    combo.blockSignals(True)
    combo.clear()
    names = set()
    for p in present:
        desc = p.description if p.description and p.description != "n/a" else ""
        desc = desc.replace("(%s)" % p.device, "").strip()          # pas de « (COM5) » en double
        combo.addItem("✓ %s — %s" % (p.device, desc) if desc else "✓ %s" % p.device, p.device)
        names.add(p.device.upper())
    if present:
        combo.insertSeparator(combo.count())
    if WINDOWS:
        for i in range(1, 100):
            if "COM%d" % i not in names:
                combo.addItem("COM%d" % i, "COM%d" % i)
    else:      # Linux : cables USB (FTDI, CP210x...), ports USB des postes recents, ports serie du PC
        for dev in ["/dev/ttyUSB%d" % i for i in range(10)] + ["/dev/ttyACM%d" % i for i in range(10)] + \
                   ["/dev/ttyS%d" % i for i in range(4)]:
            if dev.upper() not in names:
                combo.addItem(dev, dev)
    idx = combo.findData(current)
    if idx < 0:
        idx = next((i for i in range(combo.count()) if (combo.itemData(i) or "").upper() == (current or "").upper()), -1)
    if idx >= 0:
        combo.setCurrentIndex(idx)
    else:
        combo.setEditText(current or "")
    if combo.lineEdit():
        combo.lineEdit().setCursorPosition(0)       # le debut (« COM5 ») toujours visible
    combo.blockSignals(False)


def port_name(text):
    """'✓ COM5 — Silicon Labs...' -> 'COM5' ; un texte tape a la main est garde tel quel."""
    import re
    t = (text or "").replace("✓", "").strip()
    m = re.match(r"(COM\d+)\b", t, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    return t.split(" — ")[0].strip()


def netssl_explain(e):
    from . import netssl
    return netssl.explain(e)


def mono(size=10, bold=False):
    f = QFont("Consolas")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(size)
    f.setBold(bold)
    return f


# =============================================================================
# Apercu : meteo et images deplacables a la souris
# =============================================================================
def clipboard_image(mime=None):
    """0.14.0 : image du presse-papiers (copie d'image, capture d'ecran, ou fichier image copie), ou None.
    0.17.0 : ou d'un fichier lache sur l'apercu (mime donne)."""
    if mime is None:
        mime = QApplication.clipboard().mimeData()
    if mime is None:
        return None
    if mime.hasImage():
        img = QImage(mime.imageData())
        if not img.isNull():
            return img
    if mime.hasUrls():
        for url in mime.urls():
            path = url.toLocalFile()
            if path and path.lower().endswith(IMG_EXT) and os.path.isfile(path):
                img = QImage(path)
                if not img.isNull():
                    return img
    return None


def _gif_links(mime):
    """Adresses de GIF dans ce qui a ete copie : fichier, lien, ou image copiee dans un navigateur (HTML)."""
    import re
    links = [u.toString() for u in mime.urls()] if mime.hasUrls() else []
    if mime.hasHtml():
        links += re.findall(r"""<img[^>]+src=["']([^"']+)["']""", mime.html(), re.I)
    if mime.hasText():
        links += mime.text().split()
    seen = []
    for u in links:
        u = u.strip().replace("&amp;", "&")
        if u not in seen and u.lower().split("?")[0].split("#")[0].endswith(".gif"):
            seen.append(u)
    return seen


def clipboard_gif(mime=None):
    """0.17.0 : octets d'un GIF anime copie (fichier GIF, image d'une page web, ou donnees image/gif), ou None."""
    from .extras import is_animated_gif
    if mime is None:
        mime = QApplication.clipboard().mimeData()
    if mime is None:
        return None
    if "image/gif" in mime.formats():
        data = bytes(mime.data("image/gif"))
        if is_animated_gif(data):
            return data
    for u in _gif_links(mime):
        data = None
        try:
            if u.lower().startswith(("http://", "https://")):
                import urllib.request
                from . import netssl
                req = urllib.request.Request(u, headers={"User-Agent": "LiveCam"})
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    with netssl.urlopen(req, 8) as r:
                        data = r.read(30 * 1024 * 1024 + 1)
                finally:
                    QApplication.restoreOverrideCursor()
                if len(data) > 30 * 1024 * 1024:
                    data = None
            else:
                from PySide6.QtCore import QUrl
                path = QUrl(u).toLocalFile() if u.lower().startswith("file:") else u
                if os.path.isfile(path):
                    with open(path, "rb") as f:
                        data = f.read(30 * 1024 * 1024 + 1)
        except Exception:
            data = None
        if data and is_animated_gif(data):
            return data
    return None


class PreviewLabel(QLabel):
    """Apercu video. Glisser = deplacer la meteo / l'image ; molette = taille ;
    double-clic = retour au coin d'origine.
    0.12.0 : sur l'image d'une camera, molette = zoom (agrandir / reduire), glisser = se deplacer
    dans l'image agrandie, double-clic = retour a 100 %. Ctrl + molette zoome dans la camera incrustee.
    0.14.0 : image collee (Ctrl+V) ; les images se redimensionnent en tirant leur coin bas-droit."""
    ORDER = ("tchat", "horloge", "morse", "weather", "bulle", "colle", "slideshow", "logo", "pip2", "pip")    # du dessus vers le dessous
    RESIZABLE = ("tchat", "horloge", "morse", "bulle", "colle", "logo", "slideshow")      # taille = largeur en % de la video
    GRIP = 14                                       # taille de la poignee (pixels de l'ecran)
    small = False                                   # 0.24.0 : le retour Twitch est en grand a sa place

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setMouseTracking(True)
        self.drag = None
        self.hover = None
        self.pan = None
        self.hover_cam = None
        self.resizing = None
        self.grip_key = None
        self.setAcceptDrops(True)                 # 0.17.0 : glisser-deposer une image
        self.tip_drag = False                       # 0.16.1 : on tire la pointe de la bulle
        self.on_tip = False
        self.cw_slider = None                       # 0.19.0 : curseur du decodeur tire sur l'apercu
        self.cw_hover = None

    def set_small(self, on):
        self.small = on
        self.drag = self.hover = self.pan = self.hover_cam = self.resizing = self.grip_key = None
        self.tip_drag = self.on_tip = False
        self.cw_slider = self.cw_hover = None
        self.setCursor(Qt.PointingHandCursor if on else Qt.ArrowCursor)
        self.setToolTip(tr("Cliquez pour remettre la caméra en grand") if on else "")

    def event(self, ev):
        """En petit, un clic remet la camera en grand ; rien ne se deplace par erreur sur la video."""
        if self.small and ev.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseMove,
                                        QEvent.MouseButtonDblClick, QEvent.Wheel):
            if ev.type() == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
                QTimer.singleShot(0, lambda: self.win.swap_retour(False))
            return True
        return super().event(ev)

    # --- conversions ecran -> image video
    def _geom(self):
        st = self.win.station
        pix = self.pixmap()
        if st is None or pix is None or pix.isNull():
            return None
        pw, ph = pix.width() / pix.devicePixelRatio(), pix.height() / pix.devicePixelRatio()
        ox, oy = (self.width() - pw) / 2, (self.height() - ph) / 2
        return ox, oy, pw / st.W, st

    def to_frame(self, pt):
        g = self._geom()
        if not g:
            return None
        ox, oy, k, st = g
        return (pt.x() - ox) / k, (pt.y() - oy) / k

    def element_at(self, pt):
        f = self.to_frame(pt)
        comp = self.win.station.compositor if self.win.station else None
        if not f or not comp:
            return None
        for key in self.ORDER:
            box = comp.boxes().get(key)
            if box and box[0] <= f[0] <= box[0] + box[2] and box[1] <= f[1] <= box[1] + box[3]:
                return key
        return None

    def box_on_screen(self, key):
        """Zone d'un element dans le widget (x, y, largeur, hauteur), ou None."""
        g = self._geom()
        comp = self.win.station.compositor if self.win.station else None
        box = comp.boxes().get(key) if (g and comp) else None
        if not box:
            return None
        ox, oy, k, st = g
        return ox + box[0] * k, oy + box[1] * k, box[2] * k, box[3] * k

    def grip_at(self, pt):
        """0.14.0 : image dont la poignee (coin bas-droit) est sous la souris."""
        for key in self.RESIZABLE:
            r = self.box_on_screen(key)
            if r and abs(pt.x() - (r[0] + r[2])) <= self.GRIP and abs(pt.y() - (r[1] + r[3])) <= self.GRIP:
                return key
        return None

    def tip_on_screen(self):
        """0.16.1 : bout de la pointe de la bulle dans le widget (x, y), ou None."""
        g = self._geom()
        comp = self.win.station.compositor if self.win.station else None
        t = getattr(comp, "bubble_tip", None) if comp else None
        if not g or not t or "bulle" not in comp.boxes():
            return None
        ox, oy, k, st = g
        return ox + t[0] * k, oy + t[1] * k

    def tip_at(self, pt):
        t = self.tip_on_screen()
        return bool(t) and abs(pt.x() - t[0]) <= self.GRIP and abs(pt.y() - t[1]) <= self.GRIP

    def move_tip(self, pt):
        """0.16.1 : la pointe de la bulle suit la souris (gardee par rapport au coin de la bulle)."""
        f = self.to_frame(pt)
        st = self.win.station
        box = st.compositor.boxes().get("bulle") if st else None
        if not f or not box:
            return
        o = max(2.0, 3.0 * st.H / 1080.0) / 2 + 1       # le trait autour de la bulle
        f = (max(0, min(st.W, f[0])), max(0, min(st.H, f[1])))
        self.elem_cfg("bulle")["tip"] = [round((f[0] - box[0] - o) / st.W, 4), round((f[1] - box[1] - o) / st.H, 4)]
        self.update()

    def paintEvent(self, ev):
        super().paintEvent(ev)
        key = (self.resizing[0] if self.resizing else None) or (self.drag[0] if self.drag else None) or self.hover
        if self.tip_drag:
            key = "bulle"
        if key not in self.RESIZABLE:
            return
        r = self.box_on_screen(key)
        if not r:
            return
        p = QPainter(self)                            # dessine dans l'apercu seulement, pas dans le direct
        p.setPen(QPen(QColor(255, 159, 26), 1, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(r[0], r[1], r[2], r[3]))
        g = self.GRIP - 4
        p.setPen(QPen(QColor(30, 30, 30), 1))
        p.setBrush(QColor(255, 159, 26))
        p.drawRect(QRectF(r[0] + r[2] - g / 2, r[1] + r[3] - g / 2, g, g))
        t = self.tip_on_screen() if key == "bulle" else None
        if t:                                         # 0.16.1 : poignee ronde au bout de la pointe
            p.setPen(QPen(QColor(30, 30, 30), 1.5))
            p.setBrush(QColor(255, 159, 26))
            p.drawEllipse(QRectF(t[0] - g / 2 - 1, t[1] - g / 2 - 1, g + 2, g + 2))
        p.end()

    def camera_at(self, pt):
        f = self.to_frame(pt)
        comp = self.win.station.compositor if self.win.station else None
        if not f or not comp or not hasattr(comp, "camera_at"):
            return None
        hit = comp.camera_at(*f)
        return (hit[0], hit[1], f) if hit else None

    def zoom_cfg(self, idx):
        cams = self.win.cfg.get("cameras", [])
        if not 0 <= idx < len(cams):
            return None
        zc = cams[idx].get("zoom")
        if not isinstance(zc, dict):
            zc = cams[idx]["zoom"] = {"z": 1.0, "cx": 0.5, "cy": 0.5}
        return zc

    def _zoom_tip(self, pt, z):
        QToolTip.showText(self.mapToGlobal(pt.toPoint()), tr("Zoom caméra : %d %%") % round(z * 100), self)

    def zoom_camera(self, pt, steps):
        """Molette sur une camera : agrandit / reduit en gardant le point sous la souris."""
        hit = self.camera_at(pt)
        if not hit:
            return False
        idx, r, f = hit
        zc = self.zoom_cfg(idx)
        if zc is None:
            return False
        z0 = zoom_value(zc)
        z1 = z0 * (1.1 ** steps)
        if (z0 - 1) * (z1 - 1) < 0:          # on passe par 100 % : on s'y arrete
            z1 = 1.0
        z1 = round(max(ZOOM_MIN, min(ZOOM_MAX, z1)), 3)
        u = min(1.0, max(0.0, (f[0] - r[0]) / max(1, r[2])))
        v = min(1.0, max(0.0, (f[1] - r[1]) / max(1, r[3])))
        c0 = zoom_center(zc, z0)
        # point de l'image sous la souris, garde sous la souris apres le zoom
        if z0 > 1:
            px, py = c0[0] + (u - 0.5) / z0, c0[1] + (v - 0.5) / z0
        else:
            px, py = (u - c0[0]) / z0 + 0.5, (v - c0[1]) / z0 + 0.5
        px, py = min(1.0, max(0.0, px)), min(1.0, max(0.0, py))
        if z1 > 1:
            nc = {"cx": px - (u - 0.5) / z1, "cy": py - (v - 0.5) / z1}
        else:
            nc = {"cx": u - (px - 0.5) * z1, "cy": v - (py - 0.5) * z1}
        zc["z"] = z1
        zc["cx"], zc["cy"] = (round(c, 4) for c in zoom_center(nc, z1))
        save_config(self.win.cfg)
        self._zoom_tip(pt, z1)
        self._hover_camera(pt)
        return True

    def _hover_camera(self, pt):
        hit = self.camera_at(pt)
        zoomed = bool(hit) and abs(zoom_value(self.zoom_cfg(hit[0])) - 1) > 0.001
        state = (hit[0], zoomed) if hit else None
        if state != self.hover_cam:
            self.hover_cam = state
            self.setCursor(Qt.OpenHandCursor if zoomed else Qt.ArrowCursor)
            self.setToolTip(tr("Molette : zoom de la caméra · glisser pour se déplacer dans l'image agrandie "
                               "ou placer l'image réduite · double-clic pour revenir à 100 %") if hit else "")

    def elem_cfg(self, key):
        if key in ("pip", "pip2"):
            return self.win.cfg.setdefault(key, {"pos": None, "size": 30 if key == "pip" else 24})
        return self.win.cfg["weather"] if key == "weather" else self.win.cfg["images"][key]

    # --- 0.19.0 : la fenetre du decodeur incrustee sur la video garde ses commandes actives
    def morse_control_at(self, pt):
        """Commande de la fenetre du decodeur (bouton, menu, case, curseur, spectre...) sous la souris,
        quand cette fenetre est incrustee sur la video : (widget, point dans le widget) ou None."""
        mc = self.win.cfg["images"].get("morse") or {}
        mw = getattr(self.win, "morse_win", None)
        if not (mc.get("enabled") and mc.get("panel")) or mw is None:
            return None
        r = self.box_on_screen("morse")
        if not r or r[2] <= 0 or r[3] <= 0:
            return None
        if not (r[0] <= pt.x() <= r[0] + r[2] and r[1] <= pt.y() <= r[1] + r[3]):
            return None
        wp = QPoint(int((pt.x() - r[0]) / r[2] * mw.width()), int((pt.y() - r[1]) / r[3] * mw.height()))
        w = mw.childAt(wp)
        while w is not None and w is not mw:
            if isinstance(w, (QAbstractButton, QComboBox, QAbstractSpinBox, QSlider, MorseSpectrum)):
                return (w, w.mapFrom(mw, wp)) if w.isEnabled() else None
            w = w.parentWidget()
        return None

    def _cw_refresh(self):
        try:
            self.win.grab_morse_panel()          # on voit tout de suite le changement
        except Exception:
            pass

    def _cw_slider_to(self, sl, x):
        v = sl.minimum() + round(max(0.0, min(1.0, x / max(1, sl.width()))) * (sl.maximum() - sl.minimum()))
        sl.setValue(int(v))
        mw = self.win.morse_win
        if mw is not None and sl is getattr(mw, "squelch", None):
            QToolTip.showText(QCursor.pos(), tr("Squelch") + " : " + mw.sq_label.text(), self)

    def morse_press(self, hit, gpos):
        w, lp = hit
        if isinstance(w, QAbstractButton):
            w.click()
        elif isinstance(w, QComboBox):
            from PySide6.QtWidgets import QMenu
            m = QMenu(self)
            acts = []
            for i in range(w.count()):
                a = m.addAction(w.itemText(i))
                a.setCheckable(True)
                a.setChecked(i == w.currentIndex())
                acts.append(a)
            got = m.exec(gpos)
            if got in acts:
                w.setCurrentIndex(acts.index(got))
        elif isinstance(w, QAbstractSpinBox):
            w.stepBy(1 if lp.y() < w.height() / 2 else -1)
        elif isinstance(w, QSlider):
            self.cw_slider = w
            self._cw_slider_to(w, lp.x())
        elif isinstance(w, MorseSpectrum):
            w.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPointF(lp), QPointF(gpos),
                                          Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        self._cw_refresh()

    def morse_wheel(self, hit, step):
        w = hit[0]
        if isinstance(w, QComboBox):
            w.setCurrentIndex(max(0, min(w.count() - 1, w.currentIndex() - step)))
        elif isinstance(w, QAbstractSpinBox):
            w.stepBy(step)
        elif isinstance(w, QSlider):
            w.setValue(w.value() + step * max(1, w.singleStep()))
        else:
            return False
        self._cw_refresh()
        return True

    # --- souris
    def mousePressEvent(self, ev):
        grip = self.grip_at(ev.position()) if ev.button() == Qt.LeftButton else None
        if grip:                                       # 0.14.0 : tirer le coin = changer la taille
            g = self._geom()
            box = self.win.station.compositor.boxes()[grip]
            self.resizing = (grip, box, ev.position().x(), g[2], ev.position().y(),
                             int(self.elem_cfg(grip).get("size", 15)))
            self.setCursor(Qt.SizeFDiagCursor)
            return
        hit = self.morse_control_at(ev.position()) if ev.button() == Qt.LeftButton else None
        if hit:                                        # 0.19.0 : commande du decodeur incruste
            self.morse_press(hit, ev.globalPosition().toPoint())
            return
        if ev.button() == Qt.LeftButton and self.tip_at(ev.position()):    # 0.16.1 : tirer la pointe
            self.tip_drag = True
            self.setCursor(Qt.CrossCursor)
            return
        key = self.element_at(ev.position())
        if ev.button() == Qt.LeftButton and key:
            box = self.win.station.compositor.boxes()[key]
            self.drag = (key, self.to_frame(ev.position()), box[0], box[1])
            self.setCursor(Qt.ClosedHandCursor)
            return
        hit = self.camera_at(ev.position()) if ev.button() == Qt.LeftButton and not key else None
        if hit:
            zc = self.zoom_cfg(hit[0])
            z = zoom_value(zc)
            if abs(z - 1) > 0.001:             # agrandie : se deplacer dedans ; reduite : la placer
                self.pan = (hit[0], hit[1], hit[2], zoom_center(zc, z), z)
                self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev):
        if self.cw_slider:
            sl = self.cw_slider
            r = self.box_on_screen("morse")
            mw = self.win.morse_win
            if r and mw is not None:
                x = (ev.position().x() - r[0]) / r[2] * mw.width()
                self._cw_slider_to(sl, sl.mapFrom(mw, QPoint(int(x), 0)).x())
                self._cw_refresh()
            return
        if self.tip_drag:
            self.move_tip(ev.position())
            return
        if self.resizing:
            key, box, x0, k, y0, size0 = self.resizing
            st = self.win.station
            c = self.elem_cfg(key)
            if key == "morse" and c.get("full", True):  # 0.19.0 : bande pleine largeur : le coin regle la hauteur
                h = max(8.0, box[3] + (ev.position().y() - y0) / k)
                c["size"] = max(10, min(90, int(round(size0 * h / box[3]))))
                c["pos"] = [round(box[0] / st.W, 4), round(box[1] / st.H, 4)]
                c["corner"] = "libre"
                QToolTip.showText(self.mapToGlobal(ev.position().toPoint()),
                                  tr("Taille du texte : %d") % c["size"], self)
                self.update()
                return
            w = box[2] + (ev.position().x() - x0) / k
            c["size"] = max(3, min(90, int(round(w * 100 / st.W))))
            c["corner"] = "libre"                       # le coin haut-gauche reste en place
            c["pos"] = [round(box[0] / st.W, 4), round(box[1] / st.H, 4)]
            QToolTip.showText(self.mapToGlobal(ev.position().toPoint()),
                              tr("Taille : %d %% de la largeur") % c["size"], self)
            self.update()
            return
        if self.pan:
            idx, r, start, c0, z = self.pan
            f = self.to_frame(ev.position())
            if f:
                zc = self.zoom_cfg(idx)
                if z > 1:
                    cx = c0[0] - (f[0] - start[0]) / (max(1, r[2]) * z)
                    cy = c0[1] - (f[1] - start[1]) / (max(1, r[3]) * z)
                else:                               # 0.12.1 : l'image reduite suit la souris
                    cx = c0[0] + (f[0] - start[0]) / max(1, r[2])
                    cy = c0[1] + (f[1] - start[1]) / max(1, r[3])
                zc["cx"], zc["cy"] = (round(c, 4) for c in zoom_center({"cx": cx, "cy": cy}, z))
            return
        if self.drag:
            key, start, ex, ey = self.drag
            f = self.to_frame(ev.position())
            st = self.win.station
            if f:
                c = self.elem_cfg(key)
                if key not in ("pip", "pip2"):
                    c["corner"] = "libre"
                c["pos"] = [round((ex + f[0] - start[0]) / st.W, 4), round((ey + f[1] - start[1]) / st.H, 4)]
            return
        on_tip = self.tip_at(ev.position())
        if on_tip != self.on_tip:
            self.on_tip = on_tip
            self.hover = None
        if on_tip:
            self.setCursor(Qt.CrossCursor)
            self.setToolTip(tr("Glisser pour diriger la pointe · double-clic pour la remettre d'origine"))
            self.hover = "bulle"
            self.update()
            return
        cw = self.morse_control_at(ev.position())
        cw_w = cw[0] if cw else None
        if cw_w is not self.cw_hover:
            self.cw_hover = cw_w
            self.hover = None
        if cw_w is not None and not self.grip_at(ev.position()):
            self.setCursor(Qt.PointingHandCursor if not isinstance(cw_w, MorseSpectrum) else Qt.CrossCursor)
            tip = cw_w.toolTip()
            if isinstance(cw_w, (QComboBox, QAbstractSpinBox, QSlider)):
                tip = (tip + "\n" if tip else "") + tr("Clic ou molette pour changer")
            self.setToolTip(tip)
            if self.hover != "morse":
                self.hover = "morse"
                self.update()
            return
        grip = self.grip_at(ev.position())
        if grip != self.grip_key:
            self.grip_key = grip
            self.hover = None                           # recalcule le curseur ci-dessous
        if grip:
            self.setCursor(Qt.SizeFDiagCursor)
            self.setToolTip(tr("Tirer le coin pour agrandir ou réduire l'image"))
            self.hover = grip
            self.update()
            return
        key = self.element_at(ev.position())
        if key != self.hover:
            self.hover = key
            self.hover_cam = None
            self.setCursor(Qt.OpenHandCursor if key else Qt.ArrowCursor)
            tip = tr("Glisser pour déplacer · molette pour la taille · double-clic pour revenir au coin") if key else ""
            if key in ("pip", "pip2"):
                tip += " · " + tr("Ctrl + molette : zoom de la caméra")
            if key in self.RESIZABLE:
                tip += " · " + tr("tirer le coin pour la taille")
            if key == "colle":
                tip += " · " + tr("clic droit pour la retirer")
            if key == "tchat":
                tip += " · " + tr("clic droit pour le retirer")
            if key == "horloge":
                tip = tr("Glisser pour déplacer · molette ou coin pour la taille · double-clic pour régler "
                         "l'horloge · clic droit pour la retirer")
            if key == "morse":
                tip = tr("Glisser pour déplacer · molette ou coin pour la taille · double-clic pour ouvrir "
                         "le décodeur morse · clic droit pour le retirer")
            if key == "bulle":
                tip = tr("Glisser pour déplacer · tirer le coin pour la taille · tirer le rond pour diriger "
                         "la pointe · double-clic pour changer le texte · clic droit pour la retirer")
            self.setToolTip(tip)
            self.update()
        if not key:
            self._hover_camera(ev.position())

    def mouseReleaseEvent(self, ev):
        if self.cw_slider:
            self.cw_slider = None
            return
        if self.tip_drag:
            self.tip_drag = False
            self.on_tip = False
            self.hover = None
            save_config(self.win.cfg)
            self.mouseMoveEvent(ev)
            return
        if self.resizing:
            self.resizing = None
            self.grip_key = None
            self.hover = None
            save_config(self.win.cfg)
            self.mouseMoveEvent(ev)
            return
        if self.pan:
            self.pan = None
            self.hover_cam = None
            self._hover_camera(ev.position())
            save_config(self.win.cfg)
            return
        if self.drag:
            self.drag = None
            self.setCursor(Qt.OpenHandCursor if self.element_at(ev.position()) else Qt.ArrowCursor)
            save_config(self.win.cfg)

    def mouseDoubleClickEvent(self, ev):
        hit = self.morse_control_at(ev.position())
        if hit:                                         # 0.19.0 : commandes du decodeur incruste
            w = hit[0]
            if isinstance(w, MorseSpectrum):
                w.mouseDoubleClickEvent(ev)
                self._cw_refresh()
            elif isinstance(w, QAbstractSpinBox):
                self.morse_press(hit, ev.globalPosition().toPoint())
            return
        if self.tip_at(ev.position()):                  # 0.16.1 : pointe remise d'origine
            self.tip_drag = False
            self.elem_cfg("bulle")["tip"] = None
            save_config(self.win.cfg)
            self.update()
            return
        key = self.element_at(ev.position())
        if key == "bulle":                              # 0.16.0 : double-clic = changer le texte
            self.drag = None
            self.win.edit_bubble()
            return
        if key == "horloge":                            # 0.18.0 : double-clic = regler l'horloge
            self.drag = None
            self.win.edit_clock()
            return
        if key == "morse":                              # 0.19.0 : double-clic = fenetre du decodeur
            self.drag = None
            self.win.open_morse()
            return
        if key:
            c = self.elem_cfg(key)
            if key not in ("pip", "pip2"):
                c["corner"] = DEFAULT_CORNER[key]
            c["pos"] = None
            save_config(self.win.cfg)
            return
        hit = self.camera_at(ev.position())
        if hit:
            zc = self.zoom_cfg(hit[0])
            if zc is not None:
                zc.update({"z": 1.0, "cx": 0.5, "cy": 0.5})
                save_config(self.win.cfg)
                self._zoom_tip(ev.position(), 1.0)
                self.hover_cam = None
                self._hover_camera(ev.position())

    def wheelEvent(self, ev):
        if not ev.angleDelta().y():
            return super().wheelEvent(ev)
        step = 1 if ev.angleDelta().y() > 0 else -1
        hit = self.morse_control_at(ev.position())
        if hit and self.morse_wheel(hit, step):          # 0.19.0 : molette sur une commande du decodeur
            ev.accept()
            return
        key = self.element_at(ev.position())
        ctrl = bool(ev.modifiers() & Qt.ControlModifier)
        if not key or (ctrl and key in ("pip", "pip2")):
            if self.zoom_camera(ev.position(), step):
                ev.accept()
                return
            return super().wheelEvent(ev)
        c = self.elem_cfg(key)
        if key == "weather":
            c["scale"] = max(40, min(300, int(c.get("scale", 100)) + 10 * step))
        elif key in ("pip", "pip2"):
            c["size"] = max(10, min(60, int(c.get("size", 30)) + 2 * step))
        elif key == "morse" and c.get("full", True):     # 0.19.0 : bande pleine largeur : taille du texte
            old = int(c.get("size", 45))
            c["size"] = max(10, min(90, int(round(old * (1.1 if step > 0 else 1 / 1.1)))))
            if c["size"] == old:
                c["size"] = max(10, min(90, old + step))
            QToolTip.showText(self.mapToGlobal(ev.position().toPoint()), tr("Taille du texte : %d") % c["size"], self)
        elif key in ("colle", "logo", "slideshow", "horloge", "morse", "tchat"):
            # 0.17.0 : molette = agrandir / reduire d'environ 10 % par cran, autour du milieu de l'image
            st = self.win.station
            box = st.compositor.boxes().get(key) if st and st.compositor else None
            old = int(c.get("size", 15))
            new = max(3, min(90, int(round(old * (1.1 if step > 0 else 1 / 1.1)))))
            if new == old:
                new = max(3, min(90, old + step))
            if box and box[2]:
                nw = st.W * new / 100.0
                nh = box[3] * nw / box[2]
                max_h = (st.H - getattr(st.compositor, "band_h", 0)) * 0.8
                if nh > max_h + 1:                       # image haute : elle ne peut pas grandir plus
                    nh = max_h
                    nw = nh * box[2] / box[3]
                    new = max(3, min(new, int(nw * 100 / st.W)))
                cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
                c["corner"] = "libre"
                c["pos"] = [round(max(0, cx - nw / 2) / st.W, 4), round(max(0, cy - nh / 2) / st.H, 4)]
            c["size"] = new
            QToolTip.showText(self.mapToGlobal(ev.position().toPoint()),
                              tr("Taille : %d %% de la largeur") % new, self)
        else:
            c["size"] = max(3, min(90, int(c.get("size", 15)) + step))
        save_config(self.win.cfg)
        ev.accept()

    # 0.17.0 : lacher un fichier image (ou un GIF anime) sur l'apercu = le coller
    def dragEnterEvent(self, ev):
        m = ev.mimeData()
        if m.hasImage() or m.hasUrls() or m.hasHtml():
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev):
        ev.acceptProposedAction()

    def dropEvent(self, ev):
        if self.win.paste_image(ev.mimeData()):
            ev.acceptProposedAction()

    def contextMenuEvent(self, ev):
        """0.14.0 : clic droit = coller une image / retirer l'image collee."""
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        cw_on = bool(self.win.cfg["images"].get("morse", {}).get("enabled"))
        a_cwclr = None
        if cw_on and self.element_at(ev.pos()) == "morse":    # 0.19.2 : clic droit sur le texte morse
            a_cwclr = m.addAction(tr("Effacer le texte décodé"))
            m.addSeparator()
        a_tchat = None
        if self.element_at(ev.pos()) == "tchat":              # 0.22.0 : message du tchat Twitch
            a_tchat = m.addAction(tr("Retirer le message du tchat"))
            m.addSeparator()
        a_paste = m.addAction(tr("Coller une image (Ctrl+V)"))
        a_del = None
        if self.win.cfg["images"].get("colle", {}).get("enabled"):
            a_del = m.addAction(tr("Retirer l'image collée"))
        m.addSeparator()                                # 0.16.0 : bulle de texte
        bulle_on = self.win.cfg["images"].get("bulle", {}).get("enabled")
        a_bulle = m.addAction(tr("Changer le texte de la bulle...") if bulle_on else tr("Ajouter une bulle de texte..."))
        a_bdel = m.addAction(tr("Retirer la bulle")) if bulle_on else None
        m.addSeparator()                                # 0.18.0 : horloge UTC
        hl_on = self.win.cfg["images"].get("horloge", {}).get("enabled")
        a_hl = m.addAction(tr("Régler l'horloge...") if hl_on else tr("Afficher l'horloge UTC"))
        a_hdel = m.addAction(tr("Retirer l'horloge")) if hl_on else None
        m.addSeparator()                                # 0.19.0 : decodeur morse
        a_cw = m.addAction(tr("Décodeur morse (CW)..."))
        if cw_on and a_cwclr is None:
            a_cwclr = m.addAction(tr("Effacer le texte décodé"))
        a_cwdel = m.addAction(tr("Retirer le texte morse")) if cw_on else None
        a = m.exec(ev.globalPos())
        if a is a_paste:
            self.win.paste_image()
        elif a is not None and a is a_del:
            self.win.remove_pasted_image()
        elif a is not None and a is a_tchat:
            self.win.tchat.hide()
        elif a is a_bulle:
            self.win.edit_bubble()
        elif a is not None and a is a_bdel:
            self.win.toggle_extra("bulle", False)
        elif a is a_hl:
            if hl_on:
                self.win.edit_clock()
            else:
                self.win.toggle_extra("horloge", True)
        elif a is not None and a is a_hdel:
            self.win.toggle_extra("horloge", False)
        elif a is a_cw:
            self.win.open_morse()
        elif a is not None and a is a_cwdel:
            self.win.toggle_extra("morse", False)
        elif a is not None and a is a_cwclr:
            self.win.clear_morse_text()

    def leaveEvent(self, ev):
        self.hover = None
        self.hover_cam = None
        self.grip_key = None
        self.on_tip = False
        self.update()


class ControlsArea(QScrollArea):
    """0.19.4 : colonne des commandes. Quand la fenetre est trop basse, elle defile au lieu de
    bloquer la reduction de la fenetre."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.setObjectName("controls")
        self.setFrameShape(QScrollArea.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setWidget(panel)
        self.setStyleSheet("QScrollArea#controls { background:transparent; border:none; }")
        self.viewport().setAutoFillBackground(False)
        panel.setAutoFillBackground(False)
        self.verticalScrollBar().rangeChanged.connect(self._fit_width)
        self._fit_width()

    def scrolling(self):
        return self.verticalScrollBar().maximum() > 0

    def _fit_width(self, *_):
        """La barre de defilement se met a cote des commandes, pas par-dessus."""
        bar = self.verticalScrollBar().sizeHint().width() if self.scrolling() else 0
        self.setFixedWidth(self.panel.width() + bar)


class VolumeSlider(QSlider):
    """0.19.4 : quand la colonne defile, la molette fait defiler sans changer le volume au passage."""

    def __init__(self, area):
        super().__init__(Qt.Horizontal)
        self.area = area

    def wheelEvent(self, ev):
        if self.area.scrolling():
            ev.ignore()
        else:
            super().wheelEvent(ev)


class ChatDelegate(QStyledItemDelegate):
    """0.22.0 : une ligne du tchat : heure, pseudo dans sa couleur, texte sur plusieurs lignes au besoin."""

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.live = None                                 # numero du message affiche sur la video

    def _doc(self, msg, pal):
        base, text = pal.base().color().name(), pal.text().color().name()
        name = ensure_contrast(msg.color or "#9146FF", base, 4.5)
        muted = ensure_contrast("#808080", base, 4.5)
        doc = QTextDocument()
        doc.setDocumentMargin(3)
        doc.setDefaultFont(self.view.font())
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        doc.setDefaultTextOption(opt)
        t = "<span style='color:%s'>%s</span>&nbsp; <b style='color:%s'>%s</b><span style='color:%s'> : %s</span>" % (
            muted, time.strftime("%H:%M", time.localtime(msg.time)), name, html.escape(msg.name), text,
            html.escape(msg.text))
        if msg.id == self.live:
            t += "&nbsp; <b style='color:%s'>● %s</b>" % (ensure_contrast("#9146FF", base, 4.5),
                                                          html.escape(tr("sur la vidéo")))
        doc.setHtml(t)
        doc.setTextWidth(max(60, self.view.viewport().width()))
        return doc

    def sizeHint(self, option, index):
        doc = self._doc(index.data(Qt.UserRole), self.view.palette())
        return QSize(10, int(doc.size().height()) + 1)

    def paint(self, p, option, index):
        msg = index.data(Qt.UserRole)
        p.save()
        if msg.id == self.live:
            p.fillRect(option.rect, QColor(145, 70, 255, 45))
        p.translate(option.rect.topLeft())
        self._doc(msg, self.view.palette()).drawContents(p)
        p.restore()


class ChatPanel(QWidget):
    """0.22.0 : tchat Twitch sous l'apercu : un clic sur un message l'affiche sur la video."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.seen = (None, None, "")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(5, 5, 5, 5)
        lay.setSpacing(4)
        self.pages = QStackedWidget()
        lay.addWidget(self.pages, 1)
        # pas encore de chaine : on la demande ici
        ask = QWidget()
        al = QVBoxLayout(ask)
        al.setContentsMargins(4, 4, 4, 4)
        lab = QLabel(tr("Tapez le nom de votre chaîne Twitch pour lire son tchat ici (pas besoin de mot de passe) :"))
        lab.setWordWrap(True)
        al.addWidget(lab)
        row = QHBoxLayout()
        self.channel = QLineEdit(win.cfg["stream"]["twitch"].get("login", ""))
        self.channel.setPlaceholderText(tr("Le nom à la fin de l'adresse twitch.tv/..."))
        self.channel.returnPressed.connect(self.use_channel)
        go = QPushButton(tr("Lire le tchat"))
        go.clicked.connect(self.use_channel)
        row.addWidget(self.channel, 1)
        row.addWidget(go)
        al.addLayout(row)
        al.addStretch(1)
        self.pages.addWidget(ask)
        self.list = QListWidget()
        self.list.setSelectionMode(QListWidget.NoSelection)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setMinimumHeight(20)
        self.list.viewport().setCursor(Qt.PointingHandCursor)
        self.delegate = ChatDelegate(self.list)
        self.list.setItemDelegate(self.delegate)
        self.list.itemClicked.connect(lambda it: self.show_message(it.data(Qt.UserRole)))
        self.pages.addWidget(self.list)
        self.list.setToolTip(tr("Cliquez sur un message pour l'afficher sur la vidéo"))
        self.info = QLabel("")                           # connexion en cours, coupure...
        self.info.setWordWrap(True)                      # motif d'un refus de Twitch en entier
        self.info.setMinimumWidth(1)                     # coupe a droite, ne bloque pas la largeur
        self.info.hide()
        lay.addWidget(self.info)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.own = QLineEdit()                           # 0.22.1 : son propre message, sur la video seulement
        self.own.setPlaceholderText(tr("Écrire un message sur la vidéo..."))
        self.own.setToolTip(tr("Votre message s'affiche sur la vidéo, avec votre indicatif"))
        self.own.setMaxLength(300)
        self.own.setMinimumWidth(40)
        self.own.returnPressed.connect(self.show_own)
        row.addWidget(self.own, 1)
        self.b_own = QPushButton(tr("Afficher"))
        self.b_own.setToolTip(self.own.toolTip())
        self.b_own.setEnabled(False)
        # 0.22.2 : le curseur reste dans la ligne ; sinon le message suivant se tapait dans la liste des durees
        self.b_own.setFocusPolicy(Qt.NoFocus)
        self.b_own.clicked.connect(self.show_own)
        self.own.textChanged.connect(lambda t: self.b_own.setEnabled(bool(t.strip())))
        row.addWidget(self.b_own)
        self.send = QCheckBox(tr("+ Twitch"))            # aussi dans le tchat, avec le compte connecte
        self.send.setChecked(bool(win.cfg["chat"].get("send")) and twitch.can_send(win.cfg))
        self.send.setVisible(bool(twitch.client_id(win.cfg)))
        self.send.clicked.connect(self.set_send)
        self.send_result = None                          # rempli par le fil d'envoi : "" ou le texte de l'erreur
        self.send_note = ""                              # resultat du dernier envoi, sous la liste
        row.addWidget(self.send)
        self.seconds = QComboBox()
        for s in (10, 15, 30, 60):
            self.seconds.addItem(tr("%d secondes") % s, s)
        self.seconds.addItem(tr("Sans limite"), 0)
        self.seconds.setCurrentIndex(max(0, self.seconds.findData(win.cfg["chat"].get("seconds", 15))))
        self.seconds.setToolTip(tr("Durée d'affichage d'un message sur la vidéo"))
        self.seconds.currentIndexChanged.connect(self.set_seconds)
        row.addWidget(self.seconds)
        self.b_hide = QPushButton(tr("Retirer de la vidéo"))
        self.b_hide.clicked.connect(self.hide_message)
        row.addWidget(self.b_hide)
        lay.addLayout(row)

    def use_channel(self):
        name = tchat.channel_name(self.channel.text())
        if not name:
            QMessageBox.information(self, APP_NAME, tr("Ce n'est pas un nom de chaîne Twitch : des lettres, des "
                                                       "chiffres et « _ », 25 au plus."))
            return
        self.win.cfg["chat"]["channel"] = name
        save_config(self.win.cfg)
        self.win.tchat.start(name)
        self.refresh()

    def set_seconds(self):
        self.win.cfg["chat"]["seconds"] = self.seconds.currentData()
        save_config(self.win.cfg)

    def show_message(self, msg):
        self.win.tchat.show(msg, self.win.cfg["chat"].get("seconds", 15))
        self.refresh()

    def show_own(self):
        text = " ".join(self.own.text().split())
        if text:
            self.own.clear()
            self.own.setFocus()
            self.show_message(self.win.tchat.add_own(self.win.cfg.get("callsign") or "LiveCam", text))
            if self.send.isVisibleTo(self) and self.send.isChecked():
                self.send_to_twitch(text)

    def set_send(self, on):
        """Case « + Twitch » : la premiere fois, connexion au compte sur la page de Twitch."""
        cfg = self.win.cfg
        if on and not twitch.can_send(cfg):
            dlg = TwitchLoginDialog(twitch.client_id(cfg), self)
            on = dlg.exec() == QDialog.Accepted and bool(dlg.result)
            if on:
                acc = dlg.result
                cfg["stream"]["twitch"].update({k: acc[k] for k in ("refresh", "login", "name", "user_id")})
                # 0.22.3 : ecrire dans le tchat ne change jamais la chaine du direct
                old = cfg["stream"].get("key", "").strip()
                cfg["stream"]["twitch"]["keep_key"] = bool(old) and old != acc["key"]
                if not old:
                    cfg["stream"]["key"] = acc["key"]
                if not cfg["chat"].get("channel"):       # pas encore de chaine lue : la sienne
                    cfg["chat"]["channel"] = tchat.channel_name(acc["login"])
                    self.win.tchat.start(cfg["chat"]["channel"])
            self.send.setChecked(on)
        cfg["chat"]["send"] = bool(on)
        save_config(cfg)

    def clear_note(self, note):
        if self.send_note == note:
            self.send_note = ""
            self.refresh()

    def send_to_twitch(self, text):
        cfg, chat = self.win.cfg, self.win.tchat
        channel = chat.channel
        self.sent_to = channel or cfg["stream"]["twitch"].get("login", "")
        chat.expect(cfg["stream"]["twitch"].get("login", ""), text)

        def work():
            try:
                twitch.send_chat(cfg, channel, text)
                self.send_result = ""
            except Exception as e:
                self.send_result = getattr(e, "message", None) or _net_explain(e)
        threading.Thread(target=work, daemon=True).start()

    def hide_message(self):
        self.win.tchat.hide()
        self.refresh()

    def refresh(self):
        chat = self.win.tchat
        version, state, msgs = chat.snapshot()
        shown = chat.shown()
        live = shown.id if shown else None
        self.b_hide.setEnabled(live is not None)
        if self.send_result is not None:                 # un envoi vers Twitch vient de finir
            err, self.send_result = self.send_result, None
            self.send_note = tr("Message non envoyé à Twitch : %s") % err if err else \
                tr("Envoyé dans le tchat de %s ✓") % self.sent_to
            QTimer.singleShot(20000 if err else 4000, lambda n=self.send_note: self.clear_note(n))
            if err:
                self.win.journal.write(self.send_note)
                self.send.setChecked(self.send.isChecked() and twitch.can_send(self.win.cfg))
            save_config(self.win.cfg)                    # le jeton de renouvellement a pu changer
        if (version, live, self.send_note) == self.seen:
            return
        new_list = version != self.seen[0]
        self.seen = (version, live, self.send_note)
        self.send.setToolTip(tr("Envoyer aussi votre message dans le tchat de %s") % (
            chat.channel or self.win.cfg["stream"]["twitch"].get("login") or "Twitch"))
        self.pages.setCurrentIndex(0 if state == "off" else 1)
        text = {"connecting": tr("Connexion au tchat de %s...") % chat.channel,
                "silent": tr("Pas de réponse pour « %s » : vérifiez le nom dans Réglages > Twitch") % chat.channel,
                "lost": tr("Tchat coupé, nouvel essai...")}.get(state, "") or self.send_note
        self.info.setVisible(bool(text))
        self.info.setText(text)
        self.info.setToolTip(text)
        self.delegate.live = live
        if new_list:
            self._fill(msgs)
        self.list.scheduleDelayedItemsLayout()           # « sur la vidéo » peut prendre une ligne de plus
        self.list.viewport().update()

    def _fill(self, msgs):
        """Met la liste a jour sans tout refaire ; reste en bas si on y etait."""
        bar = self.list.verticalScrollBar()
        bottom = bar.value() >= bar.maximum() - 4
        keep = {m.id for m in msgs}
        have = set()
        for i in range(self.list.count() - 1, -1, -1):
            mid = self.list.item(i).data(Qt.UserRole).id
            if mid in keep:
                have.add(mid)
            else:
                self.list.takeItem(i)
        for m in msgs:
            if m.id not in have:
                it = QListWidgetItem()
                it.setData(Qt.UserRole, m)
                self.list.addItem(it)
        if bottom:
            QTimer.singleShot(0, self.list.scrollToBottom)


# =============================================================================
# Fenetre principale
# =============================================================================
class MainWindow(QMainWindow):
    def __init__(self, cfg, journal, debug=False, default_style="Fusion"):
        super().__init__()
        self.cfg, self.journal, self.debug = cfg, journal, debug
        self.default_style = default_style
        self.station = None
        _mc = cfg["images"].get("morse") or {}
        self.cw = morse.MorseDecoder(freq=_mc.get("freq") or None,                    # 0.19.0
                                     squelch=_mc.get("squelch_db", morse.SQUELCH_DB))
        self.cw.set_filter(_mc.get("filter", "moyen"))
        self.morse_win = None
        self.tchat = tchat.Chat(journal)                  # 0.22.0 : tchat Twitch
        self.qsl_win = None
        self.seen = 0
        self.slow_since = None
        self.setWindowTitle("%s  v%s" % (APP_NAME, VERSION))

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        # ---- colonne gauche : apercu, etat, journal
        left = self.left = QVBoxLayout()
        root.addLayout(left, 1)
        self.preview = PreviewLabel(self)
        self.preview.setMinimumSize(320, 180)            # 0.19.4 : 768 x 432 avant
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background:#111;")
        self.upd_bar = QWidget()
        self.upd_bar.setStyleSheet("background:#ff9f1a; border-radius:4px;")
        ub = QHBoxLayout(self.upd_bar)
        ub.setContentsMargins(10, 4, 6, 4)
        self.upd_lbl = QLabel("")
        self.upd_lbl.setStyleSheet("color:#1a1a1a; font-weight:bold; background:transparent;")
        ub.addWidget(self.upd_lbl, 1)
        for text, fn in ((tr("Nouveautés"), self.show_update_notes), (tr("Mettre à jour"), self.do_update),
                         (tr("Ignorer cette version"), self.skip_update), (tr("Plus tard"), lambda: self.upd_bar.hide())):
            b = QPushButton(text)
            b.setStyleSheet("QPushButton { background:#fff3e0; color:#1a1a1a; border:1px solid #c77700;"
                            " border-radius:4px; padding:3px 8px; }")
            b.clicked.connect(fn)
            ub.addWidget(b)
        self.upd_bar.hide()
        left.addWidget(self.upd_bar)
        self.upd_info = None
        self.upd_result = None
        self.upd_progress = None
        self.update_after_live = False
        left.addWidget(self.preview, 1)
        self.status = QLabel(tr("Prêt"))
        self.status.setFont(mono(11, True))
        self.status.setMinimumWidth(1)                   # 0.19.4 : coupe a droite, ne bloque plus la largeur
        left.addWidget(self.status)
        self.warning = QLabel("")
        self.warning.setStyleSheet("font-weight:bold;")
        self.warning.setWordWrap(True)
        left.addWidget(self.warning)
        # 0.23.0 : direct coupe : bandeau rouge et bouton pour reprendre
        self.watch = antenne.Watch(self.journal)
        self.cut = ""
        self.resumed = 0
        self.cut_bar = QWidget()
        self.cut_bar.setObjectName("cut_bar")
        self.cut_bar.setAttribute(Qt.WA_StyledBackground)
        self.cut_bar.setStyleSheet("#cut_bar { background:#c62828; border-radius:4px; }")
        cb = QHBoxLayout(self.cut_bar)
        cb.setContentsMargins(10, 6, 6, 6)
        self.cut_lbl = QLabel("")
        self.cut_lbl.setWordWrap(True)
        self.cut_lbl.setMinimumWidth(1)
        self.cut_lbl.setStyleSheet("color:white; font-weight:bold; background:transparent;")
        cb.addWidget(self.cut_lbl, 1)
        self.cut_btn = QPushButton(tr("REPRENDRE LE DIRECT"))
        self.cut_btn.setToolTip(tr("Refait la connexion avec Twitch"))
        self.cut_btn.setStyleSheet("QPushButton { background:white; color:#c62828; font-weight:bold; border:none;"
                                   " border-radius:4px; padding:7px 12px; }")
        self.cut_btn.clicked.connect(self.resume_live)
        cb.addWidget(self.cut_btn)
        self.cut_bar.hide()
        left.addWidget(self.cut_bar)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(mono(9))
        # 0.22.0 : le tchat Twitch et le journal se partagent la place sous l'apercu
        self.chat_panel = ChatPanel(self)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.chat_panel, tr("Tchat Twitch"))
        self.tabs.addTab(self.log, tr("Journal"))
        if not cfg["chat"].get("channel"):
            self.tabs.setCurrentWidget(self.log)
        # 0.20.2 : sur un ecran bas, la case Twitch vient ici, a cote du journal
        self.bottom = QWidget()
        self.bottom_row = QHBoxLayout(self.bottom)
        self.bottom_row.setContentsMargins(0, 0, 0, 0)
        self.bottom_row.addWidget(self.tabs, 1)
        self.bottom.setMinimumSize(1, 40)                # ne bloque pas la reduction de la fenetre
        left.addWidget(self.bottom)

        # ---- colonne droite : commandes
        right = QVBoxLayout()
        panel = QWidget()
        panel.setLayout(right)
        panel.setFixedWidth(PANEL_W)
        self.controls = ControlsArea(panel)
        root.addWidget(self.controls)

        g = QGroupBox(tr("Scène"))
        v = QVBoxLayout(g)
        self.scene_buttons = {}
        self.scene_grid = QGridLayout()
        v.addLayout(self.scene_grid)
        for key, label in SCENES:
            b = QRadioButton(label)
            b.toggled.connect(lambda on, k=key: on and self.set_scene(k))
            self.scene_grid.addWidget(b, len(self.scene_buttons), 0)
            self.scene_buttons[key] = b
        extra_row = QGridLayout()                # 0.19.0 : 9 boutons -> 2 lignes de 5 (lisibles en entier)
        extra_row.setSpacing(3)
        self.extra_buttons = {}
        for key, label, tip in (("weather", tr("Météo"), tr("Afficher la météo sur la vidéo")),
                                ("logo", tr("Image"), tr("Afficher l'image fixe (logo, QSL...)")),
                                ("slideshow", tr("Diapo"), tr("Faire défiler les images du dossier choisi")),
                                ("bulle", tr("Bulle"), tr("Bulle de texte sur la vidéo (double-clic dessus pour "
                                                          "changer le texte)")),
                                ("horloge", tr("UTC"), tr("Horloge UTC sur la vidéo (double-clic dessus pour "
                                                            "la régler)")),
                                ("morse", tr("CW"), tr("Décodeur morse : le texte reçu s'affiche sur la vidéo "
                                                       "(double-clic dessus pour le régler)")),
                                ("ticker", tr("Bandeau"), tr("Bandeau de texte défilant")),
                                ("frame", tr("Contour"), tr("Contour décoratif autour de l'image")),
                                ("pause", tr("Pause"), tr("Écran de pause en plein écran"))):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setMinimumWidth(10)
            b.setStyleSheet("QPushButton { padding:3px 2px; }")
            b.clicked.connect(lambda on, k=key: self.toggle_extra(k, on))
            extra_row.addWidget(b, len(self.extra_buttons) // 5, len(self.extra_buttons) % 5)
            self.extra_buttons[key] = b
        self.qsl_btn = QPushButton(tr("QSL"))            # 0.20.0 : 10e case de la grille
        self.qsl_btn.setToolTip(tr("Créer ma carte QSL avec l'image de la caméra ou une image importée"))
        self.qsl_btn.setMinimumWidth(10)
        self.qsl_btn.setStyleSheet("QPushButton { padding:3px 2px; }")
        self.qsl_btn.clicked.connect(self.open_qsl)
        extra_row.addWidget(self.qsl_btn, 1, 4)
        v.addLayout(extra_row)
        # 0.10.0 : reactions animees : un clic fait monter l'emoticone sur l'image du direct
        # (dans le groupe Scene, pour ne pas allonger la colonne sur les petits ecrans)
        row = QHBoxLayout()
        row.setSpacing(3)
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QIcon, QKeySequence, QShortcut
        self.emote_buttons = []
        for n, (key, label) in enumerate(emotes.EMOTES):
            b = QPushButton()
            self.emote_buttons.append(b)
            b.setIcon(QIcon(emotes.icon(key, 56)))
            b.setIconSize(QSize(22, 22))
            b.setFixedHeight(30)
            b.setToolTip(tr("%s : faire monter l'émoticône sur l'image (Ctrl+%d)") % (label, n + 1))
            b.clicked.connect(lambda _=False, k=key: self.fire_emote(k))
            row.addWidget(b)
            QShortcut(QKeySequence("Ctrl+%d" % (n + 1)), self, activated=lambda k=key: self.fire_emote(k))
        v.addLayout(row)
        # 0.14.0 : Ctrl+V colle une image sur la video (les zones de texte gardent leur propre Ctrl+V)
        QShortcut(QKeySequence.Paste, self, activated=self.paste_image)
        right.addWidget(g)

        g = QGroupBox(tr("Caméra"))
        v = QVBoxLayout(g)
        self.cam_grid = QGridLayout()
        v.addLayout(self.cam_grid)
        self.cam_buttons = []
        dual = QHBoxLayout()
        self.dual_side = QRadioButton(tr("Côte à côte"))
        self.dual_pip = QRadioButton(tr("Incrustation"))
        self.dual_swap = QPushButton(tr("Inverser"))
        self.dual_swap.setToolTip(tr("Met la caméra suivante en grand (grande / petites, gauche / droite)"))
        self.dual_side.toggled.connect(lambda on: on and self.set_dual("side"))
        self.dual_pip.toggled.connect(lambda on: on and self.set_dual("pip"))
        self.dual_swap.clicked.connect(self.swap_cameras)
        for wdg in (self.dual_side, self.dual_pip, self.dual_swap):
            dual.addWidget(wdg)
        self.dual_label = QLabel(tr("Plusieurs caméras activées :"))
        self.dual_label.setProperty("role", "hint")
        v.addWidget(self.dual_label)
        v.addLayout(dual)
        right.addWidget(g)

        g = QGroupBox(tr("Postes"))
        v = QVBoxLayout(g)
        self.rig_box = v
        row = QHBoxLayout()                      # 0.24.0 : cadran ou retour du direct
        row.setSpacing(3)
        self.meter_btn = QPushButton(tr("S-mètre"))
        self.retour_btn = QPushButton(tr("Retour Twitch"))
        self.retour_btn.setToolTip(tr("Voir le direct comme les spectateurs, avec quelques secondes de retard"))
        for b, on in ((self.meter_btn, False), (self.retour_btn, True)):
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, o=on: self.show_retour(o))
            row.addWidget(b)
        v.addLayout(row)
        self.swap_btn = QPushButton("⇄ " + tr("Échanger"))
        self.swap_btn.setToolTip(tr("Met le retour Twitch en grand à la place de la caméra, et inversement. "
                                    "Le direct ne change pas."))
        self.swap_btn.setStyleSheet("QPushButton { padding:3px 6px; }")
        self.swap_btn.clicked.connect(lambda _=False: self.swap_retour(not self.swapped))
        self.swap_btn.hide()
        row.addWidget(self.swap_btn)
        self.player = self.player_win = None
        self.swapped = False
        self.rig_panel = RigPanel()
        self.rig_panel.pinned = self.cfg.get("meter_rig")
        self.rig_panel.on_pin = self._pin_meter
        v.addWidget(self.rig_panel)
        right.addWidget(g)

        g = QGroupBox(tr("Son"))
        self.audio_grid = QGridLayout(g)
        self.audio_rows = []
        right.addWidget(g)

        g = QGroupBox(tr("Twitch"))
        v = QVBoxLayout(g)
        self.bw_test = QCheckBox(tr("Test de bande passante (rien n'est diffusé)"))
        self.bw_test.setChecked(bool(cfg["stream"].get("bandwidth_test")))
        self.bw_test.toggled.connect(lambda on: cfg["stream"].__setitem__("bandwidth_test", on))
        v.addWidget(self.bw_test)
        self.live_btn = QPushButton(tr("DÉMARRER LE DIRECT"))
        self.live_btn.setMinimumHeight(48)
        self.live_btn.clicked.connect(self.toggle_live)
        v.addWidget(self.live_btn)
        self.settings_btn = QPushButton(tr("Réglages..."))
        self.settings_btn.clicked.connect(self.open_settings)
        self.guide_btn = QPushButton(tr("Guide (PDF)"))            # 0.7.1 : guide d'installation
        self.guide_btn.setToolTip(tr("Guide d'installation et de réglage de LiveCam (PDF)"))
        self.guide_btn.clicked.connect(lambda: open_guide(self))
        row = QHBoxLayout()
        row.addWidget(self.settings_btn, 2)
        row.addWidget(self.guide_btn, 1)
        v.addLayout(row)
        right.addWidget(g)
        right.addStretch(1)
        self.twitch_box = g
        self.right = right
        self.compact = self.twitch_low = False           # 0.20.2 : voir fit_controls
        self._need_rest = 0
        self._boxes = [b.layout() for b in panel.findChildren(QGroupBox)]

        self.style_live_button(False)
        self.apply_appearance()
        self.start_station()

        self.t_preview = QTimer(self)
        self.t_preview.timeout.connect(self.update_preview)
        self.t_preview.setTimerType(Qt.PreciseTimer)
        self._shown, self._next_preview = None, 0.0
        self.t_preview.start(8)                  # 0.21.1 : chaque nouvelle image (avant : 15 i/s)
        self.t_info = QTimer(self)
        self.t_info.timeout.connect(self.update_info)
        self.t_info.start(250)
        # mise a jour automatique (meme systeme qu'HFImage)
        try:
            res = updater.cleanup()          # resultat de la derniere mise a jour (comme TxPix)
            if res == "ok":
                self.journal.write(tr("Mise à jour installée : LiveCam %s") % VERSION)
            elif res == "echec":
                QTimer.singleShot(1500, lambda: QMessageBox.warning(
                    self, APP_NAME, tr("La dernière mise à jour n'a pas pu remplacer tous les fichiers.\n"
                    "Téléchargez la version complète sur la page GitHub :\n%s") % updater.PAGE_URL))
        except Exception:
            pass
        if cfg.get("check_updates", True):
            QTimer.singleShot(4000, lambda: self.check_updates(manual=False))
        QTimer.singleShot(2500, self.offer_ffmpeg)            # 0.7.2

    def start_size(self):
        """0.19.4 : taille a l'ouverture : toutes les commandes visibles si l'ecran est assez haut."""
        m = self.centralWidget().layout().contentsMargins()
        need = self.normal_height() + m.top() + m.bottom()
        room = self.screen().availableGeometry().height() - 40      # barre de titre
        self.resize(1280, max(480, min(max(760, need), room)))
        self.fit_controls()

    # ---------------------------------------------------------------- ecrans bas
    # 0.20.2 : PC portable en 1920 x 1080 avec Windows agrandi a 150 % = 640 points de haut
    # seulement. Quand la colonne ne tient pas, elle passe en disposition compacte.
    COMPACT_W, COMPACT_H = 960, 480                  # en dessous, la case Twitch reste dans la colonne

    def _rest_height(self):
        """Hauteur de la colonne sans la case des postes."""
        for lay in self._boxes:
            lay.activate()
        self.right.activate()
        return self.right.sizeHint().height() - self.rig_panel.height()

    def normal_height(self):
        """Hauteur de la colonne en disposition normale."""
        if not self.compact:
            self._need_rest = self._rest_height()
        return self._need_rest + self.rig_panel.height_for(METER_H)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.tabs.setFixedHeight(max(120, min(240, int(self.height() * 0.26))))      # 0.22.0
        self.fit_controls()

    def fit_controls(self):
        if not hasattr(self, "right"):
            return
        m = self.centralWidget().layout().contentsMargins()
        room = self.height() - m.top() - m.bottom()
        compact = self.normal_height() > room
        low = compact and self.width() >= self.COMPACT_W and self.height() >= self.COMPACT_H
        if (compact, low) != (self.compact, self.twitch_low):
            self.compact, self.twitch_low = compact, low
            self._apply_compact()
            QTimer.singleShot(0, self.fit_controls)      # une fois les cases vraiment redessinees
        if compact:                                  # le cadran prend la place qui reste
            self.rig_panel.set_meter_height(room - self._rest_height() - self.rig_panel.height_for(0))
        else:
            self.rig_panel.set_meter_height(METER_H)

    # ---------------------------------------------------------------- retour Twitch (0.24.0)
    def show_retour(self, on):
        """Le lecteur de Twitch a la place du cadran, ou dans sa fenetre si la colonne est trop petite.
        Le lecteur est ferme des qu'on revient au S-metre : plus de video recue."""
        channel = self.cfg["chat"].get("channel", "")
        if on and self.player:                           # deja ouvert
            if self.player_win:
                self.player_win.raise_()
        elif on and not channel:
            QMessageBox.information(self, APP_NAME, tr("Indiquez d'abord la chaîne à regarder dans "
                                                       "Réglages > Twitch > Chaîne du tchat."))
        elif on and not retour.available():              # Windows 7, Linux, ou WebView2 absent
            self.journal.write(tr("Retour Twitch : ouvert dans le navigateur"))
            retour.open_browser(channel)
        elif on:
            self._open_retour(channel)
        else:
            self._close_retour()
        self.refresh_retour_buttons()

    def refresh_retour_buttons(self):
        acc = (getattr(self, "colors", None) or {}).get("accent", "#3DDC97")
        for b, on in ((self.meter_btn, not self.player), (self.retour_btn, bool(self.player))):
            b.setChecked(on)
            b.setStyleSheet("QPushButton { background:%s; color:%s; font-weight:bold; border:1px solid %s;"
                            " border-radius:4px; padding:3px 2px; }" % (acc, best_text(acc), acc) if on
                            else "QPushButton { padding:3px 2px; }")

    def swap_retour(self, on):
        """Le retour Twitch en grand et la camera en petit, ou l'inverse. Seule la fenetre de LiveCam
        change : ce qui est diffuse reste le meme."""
        if not self.player or on == self.swapped:
            return
        self.swapped = on
        big, small = (self.player, self.preview) if on else (self.preview, self.player)
        slot = self.player_win.lay if self.player_win else self.rig_box
        self.player.moving = True
        self.setUpdatesEnabled(False)
        at = self.left.indexOf(small)
        self.left.removeWidget(small)
        slot.removeWidget(big)
        self.left.insertWidget(at, big, 1)
        slot.insertWidget(0 if self.player_win else 1, small)
        self.preview.setMinimumSize(*((retour.MIN_W, 225) if on else (320, 180)))      # 16/9 dans la colonne
        self.preview.set_small(on)
        self.player.show()
        self.preview.show()
        self.player.moving = False
        self.setUpdatesEnabled(True)
        self._shown = None                               # l'apercu est redessine a sa nouvelle taille
        self.refit_controls()

    def _open_retour(self, channel):
        self.player = retour.Player()
        self.player.on_state = self._retour_state
        self._retour_said = False
        self.rig_box.insertWidget(1, self.player)
        self.swap_btn.show()
        self.player.show()                               # cache, il ne compterait pas dans la hauteur
        self.rig_panel.set_show_meter(False)
        self.controls.panel.setFixedWidth(PANEL_RETOUR_W)
        self.controls._fit_width()
        self.refit_controls()
        m = self.centralWidget().layout().contentsMargins()
        room = self.height() - m.top() - m.bottom()
        if self.width() < self.COMPACT_W or self._rest_height() + self.rig_panel.height() > room:
            self._meter_back(self.player)
            self.player_win = retour.PlayerWindow(self)
            self.player_win.lay.addWidget(self.player)
            self.player_win.on_close = lambda: self.show_retour(False)
            self.player_win.show()
        self.player.show()
        self.player.start(channel)

    def _meter_back(self, player):
        self.rig_box.removeWidget(player)
        self.rig_panel.set_show_meter(True)
        self.controls.panel.setFixedWidth(PANEL_W)
        self.controls._fit_width()
        self.refit_controls()

    def _close_retour(self):
        player, win = self.player, self.player_win
        if not player:
            return
        self.swap_retour(False)                          # la camera revient toujours en grand
        self.swap_btn.hide()
        self.player = self.player_win = None
        player.stop()
        if win:
            win.on_close = lambda: None
            win.close()
            win.deleteLater()
        else:
            player.hide()
            self._meter_back(player)
            player.deleteLater()

    def _retour_state(self, state, info):
        if state in ("erreur", "injoignable"):
            self.journal.write(tr("Retour Twitch : le lecteur ne s'ouvre pas (%s)")
                               % (info.get("texte") or tr("Twitch ne répond pas")))
            QTimer.singleShot(0, lambda: self.show_retour(False))       # pas pendant l'appel de WebView2
        elif state == "lecture" and not self._retour_said:
            self._retour_said = True
            self.journal.write(tr("Retour Twitch : lecture en cours, son coupé"))

    def refit_controls(self):
        """Contenu ou theme change : la hauteur normale est mesuree a nouveau."""
        if not hasattr(self, "right"):
            return
        if self.compact:
            self.compact = self.twitch_low = False
            self._apply_compact()
        self.fit_controls()

    def _apply_compact(self):
        for lay in self._boxes:
            lay.setContentsMargins(-1, -1, -1, -1)       # -1 = marges et espacement du theme
            lay.setSpacing(-1)
            if self.compact:
                m = lay.contentsMargins()
                lay.setContentsMargins(m.left(), 3, m.right(), 4)
                lay.setSpacing(3)
        self.right.setContentsMargins(-1, -1, -1, -1)
        self.right.setSpacing(-1)
        if self.compact:
            m = self.right.contentsMargins()
            self.right.setContentsMargins(m.left(), 0, m.right(), 0)
            self.right.setSpacing(3)
        # les scenes sur une seule ligne, si les textes de la langue tiennent
        radios = list(self.scene_buttons.values())
        m = self._boxes[0].contentsMargins()
        room = self.controls.panel.width() - 2 * self.right.contentsMargins().left() - m.left() - m.right() - 8
        one = self.compact and sum(b.sizeHint().width() + 6 for b in radios) <= room
        for i, b in enumerate(radios):
            self.scene_grid.removeWidget(b)
            self.scene_grid.addWidget(b, 0 if one else i, i if one else 0)
        for b in self.emote_buttons:
            b.setFixedHeight(26 if self.compact else 30)
        self.dual_label.setVisible(not self.compact)
        if self.twitch_low:
            self.bottom_row.addWidget(self.twitch_box)
        else:
            self.right.insertWidget(self.right.count() - 1, self.twitch_box)
        self.twitch_box.show()                           # Qt cache un element qui change de place
        self._place_audio()

    def _place_audio(self):
        """Voies du son : deux lignes par voie, ou une seule en disposition compacte."""
        for i, (name, mute, bar, gain) in enumerate(self.audio_widgets):
            cells = ((name, i, 0), (bar, i, 1), (gain, i, 2), (mute, i, 3)) if self.compact else \
                    ((name, i * 2, 0), (mute, i * 2, 1), (bar, i * 2 + 1, 0), (gain, i * 2 + 1, 1))
            for w, r, c in cells:
                self.audio_grid.removeWidget(w)
                self.audio_grid.addWidget(w, r, c)
                w.show()                                 # sinon la hauteur est mesuree sans lui
            name.setToolTip(name.text() if self.compact else "")
            name.setMinimumWidth(1 if self.compact else 0)
        for c, st in enumerate((4, 3, 3, 0) if self.compact else (0, 0, 0, 0)):
            self.audio_grid.setColumnStretch(c, st)

    # ---------------------------------------------------------------- FFmpeg
    def offer_ffmpeg(self):
        """0.7.2 : FFmpeg est fourni avec LiveCam ; s'il manque quand même (lancé depuis les sources,
        fichier effacé par un antivirus…), LiveCam propose de l'installer avec winget, sans commande à taper."""
        if not self.station or self.station.ffmpeg or sys.platform != "win32":
            return
        import shutil
        if not shutil.which("winget"):
            QMessageBox.warning(self, APP_NAME, tr("FFmpeg est introuvable : le direct ne pourra pas démarrer.\n"
                                "Téléchargez à nouveau LiveCam (FFmpeg est fourni dans le zip) : %s") % updater.PAGE_URL)
            return
        if QMessageBox.question(self, APP_NAME, tr("FFmpeg est introuvable : le direct ne pourra pas démarrer.\n\n"
                                "Installer FFmpeg maintenant ? (winget install Gyan.FFmpeg, 1 à 3 minutes)")) \
                != QMessageBox.Yes:
            return
        self.install_ffmpeg()

    def install_ffmpeg(self):
        import subprocess
        from .encoder import NO_WINDOW, find_ffmpeg
        res = {}

        def work():
            try:
                r = subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg", "--silent",
                                    "--accept-source-agreements", "--accept-package-agreements"],
                                   capture_output=True, timeout=900, creationflags=NO_WINDOW)
                res["out"] = (r.stdout or b"").decode("utf-8", "replace")[-400:]
            except Exception as e:
                res["out"] = str(e)
            res["done"] = True
        threading.Thread(target=work, daemon=True).start()
        self.journal.write(tr("Installation de FFmpeg (winget)..."))
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Information)
        box.setWindowTitle(APP_NAME)
        box.setText(tr("Installation de FFmpeg en cours (1 à 3 minutes)..."))
        box.setStandardButtons(QMessageBox.NoButton)
        box.show()

        def check():
            if not res.get("done"):
                QTimer.singleShot(500, check)
                return
            box.done(0)
            path = find_ffmpeg()
            if path:
                self.station.ffmpeg, self.station.encoders = path, None
                threading.Thread(target=self.station.available_encoders, daemon=True).start()
                self.journal.write(tr("FFmpeg installé : %s") % path)
                QMessageBox.information(self, APP_NAME, tr("FFmpeg est installé : le direct peut démarrer."))
            else:
                self.journal.write(tr("FFmpeg : l'installation n'a pas abouti (%s)") % res.get("out", "").strip())
                QMessageBox.warning(self, APP_NAME, tr("L'installation de FFmpeg n'a pas abouti.\n"
                                    "Téléchargez à nouveau LiveCam (FFmpeg est fourni dans le zip) : %s")
                                    % updater.PAGE_URL)
        QTimer.singleShot(500, check)

    # ---------------------------------------------------------------- station
    def start_station(self):
        if self.station:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.station.stop(wait=True)     # attend la liberation camera / son / COM
            finally:
                QApplication.restoreOverrideCursor()
        self.station = Station(self.cfg, self.journal, self.debug)
        self.station.cw = self.cw                # 0.19.0 : le texte morse reste quand on change les reglages
        self.station.tchat = self.tchat
        self.tchat.start(self.cfg["chat"].get("channel", ""))
        self.station.start()
        # detection des encodeurs en arriere-plan (quelques secondes)
        threading.Thread(target=self.station.available_encoders, daemon=True).start()
        self.reload_controls()

    def reload_controls(self):
        cfg = self.cfg
        self.scene_buttons.get(cfg.get("scene", "camera"), self.scene_buttons["camera"]).setChecked(True)
        while self.cam_grid.count():
            w = self.cam_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.cam_buttons = []
        for i, c in enumerate(cfg["cameras"]):
            lab = QLabel(c["name"])
            btn = QPushButton()
            btn.setCheckable(True)
            btn.setFixedWidth(120)
            if not str(c.get("source", "")).strip():
                btn.setEnabled(False)
                btn.setToolTip(tr("Aucune source : à régler dans Réglages > Caméras"))
            btn.clicked.connect(lambda on, k=i: self.set_camera(k, on))
            self.cam_grid.addWidget(lab, i, 0)
            self.cam_grid.addWidget(btn, i, 1)
            self.cam_buttons.append(btn)
        self.refresh_camera_buttons()
        if hasattr(self, "extra_buttons"):
            self.refresh_extra_buttons()

        while self.audio_grid.count():
            w = self.audio_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.audio_rows = []
        self.audio_widgets = []
        for i, ch in enumerate(self.station.audio.channels):
            name = QLabel(ch.cfg["label"])
            bar = QProgressBar()
            bar.setRange(0, 60)
            bar.setTextVisible(False)
            bar.setMaximumHeight(12)
            gain = VolumeSlider(self.controls)
            gain.setRange(0, 200)
            gain.setValue(int(float(ch.cfg.get("gain", 1.0)) * 100))
            gain.setToolTip(tr("Volume"))
            gain.valueChanged.connect(lambda v, c=ch: c.cfg.__setitem__("gain", v / 100.0))
            mute = QCheckBox(tr("Muet"))
            mute.setChecked(bool(ch.cfg.get("muted")))
            mute.toggled.connect(lambda on, c=ch: c.cfg.__setitem__("muted", on))
            if not ch.cfg.get("device"):
                name.setText(ch.cfg["label"] + " " + tr("(aucun)"))
            self.audio_widgets.append((name, mute, bar, gain))
            self.audio_rows.append((ch, bar))
        self._place_audio()
        if self.player and self.player.channel != cfg["chat"].get("channel", ""):     # autre chaine
            self._close_retour()
            self.show_retour(False)
        QTimer.singleShot(0, self.refit_controls)

    def apply_appearance(self):
        ap = self.cfg.setdefault("appearance", {})
        self.colors = apply_theme(QApplication.instance(), ap, self.default_style)
        c = self.colors
        self.warning.setStyleSheet("color:%s; font-weight:bold;" % c["warning"])
        self.rig_panel.set_colors(QColor(c["accent"]), freq_color(ap, "window", c["bg"]), QColor(c["danger"]))
        self.refresh_camera_buttons()
        if hasattr(self, "extra_buttons"):
            self.refresh_extra_buttons()
            self.refresh_retour_buttons()
        QTimer.singleShot(0, self.refit_controls)

    def _extra_cfg(self, key):
        if key == "weather":
            return self.cfg["weather"]
        if key == "ticker":
            return self.cfg.setdefault("ticker", {})
        if key == "frame":
            return self.cfg.setdefault("frame", {})
        return self.cfg["images"][key]

    def paste_image(self, mime=None):
        """0.14.0 : colle l'image du presse-papiers au milieu de la video (remplace l'image collee d'avant).
        0.17.0 : un GIF anime reste anime ; mime = fichier lache sur l'apercu."""
        gif = clipboard_gif(mime)
        img = None if gif else clipboard_image(mime)
        if gif is None and img is None:
            self.journal.write(tr("Coller : le presse-papiers ne contient pas d'image"))
            return False
        folder = os.path.dirname(config_path())
        path = os.path.join(folder, "image_collee_%d.%s" % (int(time.time() * 1000), "gif" if gif else "png"))
        try:
            if gif:
                with open(path, "wb") as f:
                    f.write(gif)
            elif not img.save(path, "PNG"):
                raise OSError
        except OSError:
            self.journal.write(tr("Coller : impossible d'enregistrer l'image (%s)") % path)
            return False
        c = self.cfg["images"].setdefault("colle", {})
        self._forget_pasted(c.get("path"))
        c.update({"enabled": True, "path": path, "corner": "centre", "pos": None,
                  "size": int(c.get("size") or 30), "opacity": int(c.get("opacity") or 100)})
        save_config(self.cfg)
        self.journal.write(tr("Image collée : glissez-la pour la placer, tirez son coin pour la taille "
                              "(clic droit pour la retirer)"))
        return True

    def edit_bubble(self):
        """0.16.0 : ecrire / changer le texte de la bulle (la video montre le resultat pendant la saisie)."""
        c = self.cfg["images"].setdefault("bulle", {})
        dlg = BubbleDialog(c, self)
        ok = dlg.exec() == QDialog.Accepted
        save_config(self.cfg)
        self.refresh_extra_buttons()
        if ok:
            self.journal.write(tr("Bulle de texte : glissez-la pour la placer, tirez son coin pour la taille "
                                  "(double-clic pour changer le texte)"))
        return bool(c.get("enabled"))

    def edit_clock(self):
        """0.18.0 : regler l'horloge (la video montre le resultat pendant les reglages)."""
        c = self.cfg["images"].setdefault("horloge", {})
        ClockDialog(c, self).exec()
        save_config(self.cfg)
        self.refresh_extra_buttons()

    def open_morse(self):
        """0.19.0 : fenetre du decodeur morse (reste ouverte a cote de la fenetre principale)."""
        if self.morse_win is None:
            self.morse_win = MorseWindow(self)
        self.morse_win.show()
        self.morse_win.raise_()
        self.morse_win.activateWindow()

    def open_qsl(self):
        """0.20.0 : fenetre « Ma carte QSL » ; rouverte, elle reprend l'heure et la frequence du moment."""
        if self.qsl_win is None or not self.qsl_win.isVisible():
            from .qsl import QslDialog
            if self.qsl_win is not None:
                self.qsl_win.deleteLater()
            self.qsl_win = QslDialog(self)
        self.qsl_win.show()
        self.qsl_win.raise_()
        self.qsl_win.activateWindow()

    def remove_pasted_image(self):
        c = self.cfg["images"].setdefault("colle", {})
        self._forget_pasted(c.get("path"))
        c.update({"enabled": False, "path": ""})
        save_config(self.cfg)
        self.journal.write(tr("Image collée retirée"))

    @staticmethod
    def _forget_pasted(path):
        """Efface l'ancien fichier d'image collee (seulement ceux que LiveCam a crees)."""
        if path and os.path.basename(path).startswith("image_collee_") and \
                os.path.dirname(os.path.abspath(path)) == os.path.dirname(os.path.abspath(config_path())):
            try:
                os.remove(path)
            except OSError:
                pass

    def toggle_extra(self, key, on):
        c = self._extra_cfg(key)
        if on and key == "logo" and not c.get("path"):
            QMessageBox.information(self, APP_NAME, tr("Choisissez d'abord l'image dans Réglages > Météo et images."))
            on = False
        if on and key == "slideshow" and not c.get("folder"):
            QMessageBox.information(self, APP_NAME, tr("Choisissez d'abord le dossier dans Réglages > Météo et images."))
            on = False
        if on and key == "bulle":                       # 0.16.0 : pas encore de texte -> on le demande
            if not (c.get("text") or "").strip():
                on = self.edit_bubble()
                self.refresh_extra_buttons()
                return
        if on and key == "ticker":
            from .extras import ticker_messages
            if not ticker_messages(c):
                QMessageBox.information(self, APP_NAME, tr("Écrivez d'abord un message dans Réglages > Bandeau défilant."))
                on = False
        c["active" if key == "pause" else "enabled"] = on
        if key == "morse":                              # 0.19.0 : la fenetre montre le poste ecoute
            save_config(self.cfg)
            if on:
                self.open_morse()
            if self.morse_win is not None:
                self.morse_win.sync()
        if key == "weather" and on and getattr(self.station, "weather", None):
            self.station.weather.refresh_now()
        self.refresh_extra_buttons()

    def fire_emote(self, kind):
        """0.10.0 : lance une reaction animee sur l'image (apercu et direct)."""
        comp = getattr(self.station, "compositor", None) if self.station else None
        if comp is not None:
            comp.reactions.fire(kind, self.cfg.get("emotes"))

    def refresh_extra_buttons(self):
        c = getattr(self, "colors", None) or {}
        acc = c.get("accent", "#3DDC97")
        for key, b in self.extra_buttons.items():
            cc = self._extra_cfg(key)
            on = bool(cc.get("active" if key == "pause" else "enabled"))
            b.setChecked(on)
            if on:
                col = c.get("danger", "#FF3B3B") if key == "pause" else acc
                b.setStyleSheet("QPushButton { background:%s; color:%s; font-weight:bold; border:1px solid %s;"
                                " border-radius:4px; padding:3px 2px; }" % (col, best_text(col), col))
            else:
                b.setStyleSheet("QPushButton { padding:3px 2px; }")

    def set_scene(self, key):
        self.cfg["scene"] = key

    def set_camera(self, idx, on):
        """Chaque camera s'active ou se desactive independamment (les deux possibles)."""
        act = set(self.cfg.get("active_cameras", []))
        if on:
            act.add(idx)
        else:
            act.discard(idx)
        self.cfg["active_cameras"] = sorted(act)
        self.refresh_camera_buttons()

    def set_dual(self, layout):
        self.cfg["dual_layout"] = layout

    def swap_cameras(self):
        """0.8.0 : la camera suivante passe en grand (2 cameras : echange ; 3 : tour a tour)."""
        n = max(1, len(self.cfg.get("active_cameras", [])))
        self.cfg["cam_rotate"] = (int(self.cfg.get("cam_rotate", 0) or 0) + 1) % n

    def refresh_camera_buttons(self):
        active = set(self.cfg.get("active_cameras", []))
        both = len(active) >= 2
        for wdg in (self.dual_side, self.dual_pip, self.dual_swap, self.dual_label):
            wdg.setEnabled(both)
        self.dual_swap.setText(tr("Tourner") if len(active) >= 3 else tr("Inverser"))
        self.dual_side.setText(tr("1 grande + 2 petites") if len(active) >= 3 else tr("Côte à côte"))
        self.dual_side.blockSignals(True)
        self.dual_pip.blockSignals(True)
        (self.dual_pip if self.cfg.get("dual_layout") == "pip" else self.dual_side).setChecked(True)
        self.dual_side.blockSignals(False)
        self.dual_pip.blockSignals(False)
        c = getattr(self, "colors", None) or {}
        for i, btn in enumerate(self.cam_buttons):
            on = (i in active)
            btn.setChecked(on)
            if not btn.isEnabled():
                btn.setText(tr("non réglée"))
                btn.setStyleSheet("")
            elif on:
                acc = c.get("accent", "#3DDC97")
                btn.setText(tr("ACTIVÉE"))
                # bordure explicite : le bouton est dessine entierement par le programme
                # (sinon certains styles de Windows le hachurent quand il est enfonce)
                btn.setStyleSheet("QPushButton { background:%s; color:%s; font-weight:bold; border:1px solid %s;"
                                  " border-radius:4px; padding:3px; }" % (acc, best_text(acc), acc))
            else:
                btn.setText(tr("désactivée"))
                btn.setStyleSheet("")

    # ---------------------------------------------------------------- direct
    def style_live_button(self, live):
        if live:
            self.live_btn.setText(tr("ARRÊTER LE DIRECT"))
            self.live_btn.setStyleSheet("background:#c62828; color:white; font-weight:bold; font-size:15px;")
        else:
            self.live_btn.setText(tr("DÉMARRER LE DIRECT"))
            self.live_btn.setStyleSheet("background:#2e7d32; color:white; font-weight:bold; font-size:15px;")

    # ---------------------------------------------------------------- mises a jour
    def check_updates(self, manual=False):
        """Regarde sur GitHub s'il existe une version plus recente (en arriere-plan)."""
        def work():
            try:
                self.upd_result = ("ok", updater.check(), manual)
            except Exception as e:
                self.upd_result = ("err", e, manual)
        self.upd_result = None
        threading.Thread(target=work, daemon=True).start()
        if manual:
            QApplication.setOverrideCursor(Qt.WaitCursor)
        self._wait_check(manual)

    def _wait_check(self, manual):
        if self.upd_result is None:
            QTimer.singleShot(200, lambda: self._wait_check(manual))
            return
        if manual:
            QApplication.restoreOverrideCursor()
        kind, data, manual = self.upd_result
        if kind == "err":
            self.journal.write(tr("Mise à jour : vérification impossible (%s)") % netssl_explain(data))
            if manual:
                QMessageBox.warning(self, APP_NAME, tr("Vérification impossible :\n%s") % netssl_explain(data))
            return
        if updater.frozen() and not data.get("url") and not manual:
            return     # le fichier pour ce Windows n'est pas encore en ligne (Windows 7 : ajoute apres)
        if updater.newer(data["version"], VERSION) and (manual or data["version"] != self.cfg.get("skip_version")):
            self.upd_info = data
            self.upd_lbl.setText(tr("LiveCam %s est disponible (vous avez la %s)") % (data["version"], VERSION))
            self.upd_bar.show()
            self.journal.write(tr("Mise à jour : version %s disponible") % data["version"])
        elif manual:
            QMessageBox.information(self, APP_NAME, tr("LiveCam %s est à jour.") % VERSION)

    def show_update_notes(self):
        info = self.upd_info or {}
        box = QMessageBox(self)
        box.setWindowTitle(tr("Nouveautés de la version %s") % info.get("version", "?"))
        box.setTextFormat(Qt.MarkdownText)
        box.setText((info.get("notes") or tr("Voir la page de la version sur GitHub."))[:4000]
                    + tr("\n\n[Page de la version sur GitHub](%s)") % (info.get("page") or updater.PAGE_URL))
        box.exec()

    def skip_update(self):
        if self.upd_info:
            self.cfg["skip_version"] = self.upd_info["version"]
            save_config(self.cfg)
        self.upd_bar.hide()

    def do_update(self):
        info = self.upd_info
        if not info:
            return
        if self.station and self.station.encoder:          # jamais pendant un direct
            self.update_after_live = True
            QMessageBox.information(self, APP_NAME, tr("Vous êtes en direct : la mise à jour vous sera proposée "
                                                    "dès la fin du direct."))
            return
        if not updater.frozen() or not info.get("url"):
            import webbrowser
            webbrowser.open(info.get("page") or updater.PAGE_URL)
            return
        if not updater.can_write_app():
            QMessageBox.warning(self, APP_NAME, tr("Le dossier du programme est protégé en écriture "
                                "(par exemple dans Program Files) : la mise à jour ne peut pas s'y installer.\n\n"
                                "Placez le dossier LiveCam_F4GOP dans Documents, ou téléchargez la "
                                "nouvelle version sur :\n%s") % (info.get("page") or updater.PAGE_URL))
            return
        from PySide6.QtWidgets import QProgressDialog
        dlg = QProgressDialog(tr("Téléchargement de LiveCam %s...") % info["version"], None, 0, 100, self)
        dlg.setWindowTitle(APP_NAME)
        dlg.setMinimumDuration(0)
        stop = threading.Event()
        state = {"frac": 0.0, "done": None}

        def work():
            try:
                state["done"] = ("ok", updater.download(info, lambda f: state.__setitem__("frac", f)))
            except Exception as e:
                state["done"] = ("err", e)
        threading.Thread(target=work, daemon=True).start()

        def poll():
            dlg.setValue(int(state["frac"] * 100))
            if state["done"] is None:
                QTimer.singleShot(150, poll)
                return
            dlg.close()
            kind, val = state["done"]
            if kind == "err":
                if not stop.is_set():
                    QMessageBox.warning(self, APP_NAME, tr("Mise à jour impossible :\n%s") % netssl_explain(val))
                return
            self._install_update(val)
        poll()

    def _install_update(self, folder):
        """Comme TxPix : un petit script attend la fermeture, recopie le nouveau dossier et relance."""
        save_config(self.cfg)
        try:
            started = updater.install(folder)
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, tr("Mise à jour impossible :\n%s") % e)
            return
        if started:
            self.journal.write(tr("Mise à jour installée : redémarrage"))
            if self.station:
                self.station.stop()
            self._quit_sans_question = True
            QApplication.quit()

    def resume_live(self):
        """0.23.0 : bouton du bandeau rouge."""
        enc = self.station.encoder
        if enc:
            self.journal.write(tr("Reprise du direct demandée"))
            self.watch.grace()
            enc.resume()
            self.update_info()

    def check_cut(self, enc):
        """0.23.0 : le direct est-il coupe ? Bandeau rouge, son et fenetre qui clignote une fois par coupure."""
        st, w = enc.stats, self.watch
        lost = st["restarts"] > 0 and st["state"] != "en direct"
        if lost or st["restarts"] != self.resumed:       # Twitch reverra la chaine un peu apres la reprise
            self.resumed = st["restarts"]
            w.grace()
        text = ""
        if lost or w.state == "cut":
            text = tr("DIRECT TERMINÉ")
        elif w.state == "never":
            text = tr("La chaîne %s n'est pas en ligne sur Twitch : vérifiez la clé de stream et le nom de la "
                      "chaîne dans Réglages > Twitch.") % w.channel
        if text != self.cut:
            if not self.cut:
                QApplication.beep()
                QApplication.alert(self)                 # clignote dans la barre des taches
            self.cut = text
            self.cut_lbl.setText(text)
            self.cut_bar.setVisible(bool(text))
        return {"on": tr("%s en ligne ✓"), "wait": tr("%s : attente de Twitch..."),
                "cut": tr("%s hors ligne"), "never": tr("%s hors ligne"), "unknown": tr("%s : Twitch ne répond pas"),
                "account": tr("%s : connectez-vous à Twitch pour le retour")}.get(w.state, "%s") % w.channel

    def end_watch(self):
        self.watch.stop()
        self.cut = ""
        self.cut_bar.hide()

    def toggle_live(self):
        if self.station.encoder:
            self.end_watch()
            # 0.18.1 : on arrete tout de suite, sans question (elle est posee a la fermeture du programme)
            self.station.end_live()
            self.style_live_button(False)
            self.settings_btn.setEnabled(True)
            if self.update_after_live and self.upd_info:
                self.update_after_live = False
                if QMessageBox.question(self, APP_NAME, tr("Le direct est terminé. Installer maintenant LiveCam "
                                        "%s ?") % self.upd_info["version"]) == QMessageBox.Yes:
                    self.do_update()
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            save_config(self.cfg)
            self.station.go_live()
        except RuntimeError as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        QApplication.restoreOverrideCursor()
        self.style_live_button(True)
        self.settings_btn.setEnabled(False)
        self.slow_since = None
        self.resumed = 0
        st = self.cfg["stream"]
        if "twitch" in st["server"] and not st.get("bandwidth_test"):      # un test n'est jamais en ligne
            self.watch.start(self.cfg)

    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self.station, self)
        lang_before = self.cfg.get("language", "auto")
        if dlg.exec() == QDialog.Accepted:
            save_config(self.cfg)
            if self.cfg.get("language", "auto") != lang_before:
                self.ask_restart_for_language()
            self.apply_appearance()
            self.journal.write(tr("Réglages enregistrés - redémarrage des sources"))
            try:
                self.start_station()
            except Exception as e:
                import traceback
                self.journal.write(tr("Erreur au redémarrage : %s") % e)
                QMessageBox.warning(self, APP_NAME, tr("Erreur au redémarrage des sources :\n%s\n\n"
                                    "Les réglages sont enregistrés : relancez le programme.\n"
                                    "Détail dans crash.log") % e)
                log_exception(traceback.format_exc())

    def ask_restart_for_language(self):
        """La langue se charge au demarrage : on propose de relancer LiveCam (sauf pendant le direct)."""
        from . import i18n
        new = i18n.configured_language()
        i18n.load(new)                      # la question s'affiche deja dans la nouvelle langue
        live = bool(self.station and self.station.encoder)
        if live:
            QMessageBox.information(self, APP_NAME, tr("La nouvelle langue sera utilisée au prochain démarrage de LiveCam."))
            return
        if QMessageBox.question(self, APP_NAME, tr("La nouvelle langue sera utilisée au prochain démarrage de LiveCam.")
                                + "\n\n" + tr("Redémarrer LiveCam maintenant ?")) == QMessageBox.Yes:
            from PySide6.QtCore import QProcess
            if getattr(sys, "frozen", False):
                QProcess.startDetached(sys.executable, [])
            else:
                QProcess.startDetached(sys.executable, [os.path.abspath(sys.argv[0])] + sys.argv[1:])
            self._quit_sans_question = True
            self.close()

    # ---------------------------------------------------------------- affichage
    def update_preview(self):
        frame = self.station.latest if self.station else None
        start = time.perf_counter()
        if frame is None or frame is self._shown or start < self._next_preview:
            return
        self._shown = frame
        h, w = frame.shape[:2]
        img = QImage(frame.data, w, h, w * 3, QImage.Format_BGR888)
        pix = QPixmap.fromImage(img).scaled(self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        # cadre pointille autour de l'element survole ou deplace
        key = self.preview.drag[0] if self.preview.drag else self.preview.hover
        box = self.station.compositor.boxes().get(key) if key and self.station.compositor else None
        if box:
            k = pix.width() / w
            p = QPainter(pix)
            pen = QPen(QColor(self.colors.get("accent", "#3DDC97")) if getattr(self, "colors", None)
                       else QColor("#3DDC97"), 2, Qt.DashLine)
            p.setPen(pen)
            p.drawRect(QRectF(box[0] * k - 2, box[1] * k - 2, box[2] * k + 4, box[3] * k + 4))
            p.end()
        self.preview.setPixmap(pix)
        # 30 i/s au plus ; moins si le PC est lent, pour laisser la place a la composition et au direct
        self._next_preview = start + max(0.025, 3 * (time.perf_counter() - start))

    def _pin_meter(self, idx):
        """Poste choisi pour le grand vu-metre (None = automatique)."""
        self.cfg["meter_rig"] = idx
        save_config(self.cfg)

    def clear_morse_text(self):
        """0.19.2 : efface le texte decode (sur la video et dans la fenetre) ; le signal reste appris."""
        self.cw.clear()
        if self.morse_win is not None:
            self.morse_win.refresh()
        try:
            self.grab_morse_panel()
        except Exception:
            pass

    def grab_morse_panel(self):
        """0.19.0 : « fenetre du decodeur sur la video » : copie de la vraie fenetre (meme si elle est
        fermee ou cachee derriere), 4 fois par seconde, pour l'incruster dans l'apercu et le direct."""
        mc = self.cfg["images"].get("morse") or {}
        if not (mc.get("enabled") and mc.get("panel")):
            self.cw.panel_img = None
            return
        if self.morse_win is None:
            self.morse_win = MorseWindow(self)
        w = self.morse_win
        if not w.isVisible():
            w.refresh()
        self.cw.panel_img = w.grab().toImage()

    def update_info(self):
        try:
            self.grab_morse_panel()
        except Exception:
            pass
        self.seen, lines = self.journal.since(self.seen)
        for line in lines:
            self.log.appendPlainText(line)
        self.chat_panel.refresh()

        # 0.19.4 : fenetre etroite : l'avertissement sur plusieurs lignes garde sa place sous l'apercu
        self.warning.setMinimumHeight(self.warning.heightForWidth(self.warning.width()) if self.warning.text() else 0)
        self.status.setToolTip(self.status.text())       # texte entier si la fenetre est etroite

        state = self.station.rig_state()
        nb = self.rig_panel.nb
        self.rig_panel.set_state(state)
        if self.rig_panel.nb != nb:                      # un poste de plus ou de moins : autre hauteur
            self.fit_controls()

        for ch, bar in self.audio_rows:
            bar.setValue(int(max(0, min(60, ch.level_db + 60))))
            hot = ch.level_db > -3
            bar.setStyleSheet("QProgressBar::chunk{background:%s;}"
                              % (self.colors["danger"] if hot else self.colors["accent"]))

        if self.watch.save:
            self.watch.save = False
            save_config(self.cfg)
        enc = self.station.encoder
        if not enc:
            self.status.setText(tr("Hors direct  |  aperçu %dx%d %d i/s") % (self.station.W, self.station.H,
                                                                       self.station.fps))
            self.status.setStyleSheet("")
            self.warning.setText("")
            return
        st = enc.stats
        if st["state"] == "erreur":       # erreur definitive : on arrete et on explique
            msg = enc.error or "?"
            self.end_watch()
            self.station.end_live()
            self.style_live_button(False)
            self.settings_btn.setEnabled(True)
            QMessageBox.warning(self, APP_NAME, tr("Le direct s'est arrêté sur une erreur de FFmpeg :\n\n")
                                + msg + tr("\n\nEnvoyez ce message à F4GOP."))
            return
        dur = int(time.time() - st["since"])
        label = {"en direct": tr("EN DIRECT"), "connexion": tr("CONNEXION..."),
                 "reconnexion": tr("RECONNEXION...")}.get(st["state"], st["state"].upper())
        chan = self.check_cut(enc)
        if self.watch.state == "cut":                    # LiveCam envoie, mais la chaine est coupee
            label = tr("DIRECT TERMINÉ")
        self.status.setText(tr("%s  %02d:%02d:%02d  |  %d kbps  |  %.0f i/s  |  vitesse %.2fx  |  %s") % (
            label, dur // 3600, dur // 60 % 60, dur % 60, st["bitrate"], st["fps"], st["speed"],
            ENCODER_NAMES.get(enc.encoder, enc.encoder)))
        if chan:                                         # retour de la chaine, juste apres la duree
            head, _, tail = self.status.text().partition("  |  ")
            self.status.setText("%s  |  %s  |  %s" % (head, chan, tail))
        self.status.setStyleSheet("color:%s;" % (self.colors["danger"] if st["state"] == "en direct"
                                                 else self.colors["warning"]))

        if st["state"] == "en direct" and 0 < st["speed"] < 0.95:
            self.slow_since = self.slow_since or time.time()
        else:
            self.slow_since = None
        if self.slow_since and time.time() - self.slow_since > 5:
            self.warning.setText(tr("Le PC ou la connexion ne suit pas (vitesse < 1). Baissez la résolution, "
                                 "le débit ou le préréglage x264 dans Réglages > Twitch."))
        elif st["restarts"]:
            self.warning.setText(tr("Connexions perdues depuis le début : %d (reconnexion automatique)")
                                 % st["restarts"])
        else:
            self.warning.setText("")

    def closeEvent(self, ev):
        # 0.18.1 : la confirmation oui/non se fait ici, a la fermeture du programme
        if not getattr(self, "_quit_sans_question", False):
            if self.station and self.station.encoder:
                question = tr("Le direct est en cours. Quitter quand même ?")
            else:
                question = tr("Quitter LiveCam ?")
            if QMessageBox.question(self, APP_NAME, question) != QMessageBox.Yes:
                ev.ignore()
                return
        save_config(self.cfg)
        self._close_retour()
        self.watch.stop()
        self.tchat.stop()
        if self.station:
            self.station.stop()
        ev.accept()


# =============================================================================
# Reglages
# =============================================================================
class BubbleDialog(QDialog):
    """0.16.0 : texte et aspect de la bulle. Chaque changement se voit tout de suite sur la video ;
    Annuler remet la bulle comme avant."""

    def __init__(self, c, parent=None):
        super().__init__(parent)
        import copy
        self.c, self.before = c, copy.deepcopy(c)
        self.setWindowTitle(tr("Bulle de texte"))
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Texte de la bulle (Entrée pour aller à la ligne) :")))
        self.text = QPlainTextEdit(c.get("text", ""))
        self.text.setPlaceholderText(tr("Par ex. « Bonjour à tous, QRV sur 40 m ! »"))
        self.text.setFixedHeight(90)
        lay.addWidget(self.text)
        f = QFormLayout()
        self.style = QComboBox()
        for k, lab in BUBBLE_STYLES:
            self.style.addItem(lab, k)
        self.style.setCurrentIndex(max(0, self.style.findData(c.get("style", "bulle"))))
        f.addRow(tr("Forme"), self.style)
        self.tail = QComboBox()
        for k, lab in BUBBLE_TAILS:
            self.tail.addItem(lab, k)
        self.tail.setCurrentIndex(max(0, self.tail.findData(c.get("tail", "bas-gauche"))))
        f.addRow(tr("Pointe"), self.tail)
        self.bg = QPushButton()
        self.fg = QPushButton()
        self._swatch(self.bg, c.get("bg", "#FFFFFF"))
        self._swatch(self.fg, c.get("fg", "#111111"))
        self.bg.clicked.connect(lambda: self._pick(self.bg))
        self.fg.clicked.connect(lambda: self._pick(self.fg))
        f.addRow(tr("Couleur de la bulle"), self.bg)
        f.addRow(tr("Couleur du texte et du tour"), self.fg)
        self.opacity = QSpinBox()
        self.opacity.setRange(20, 100)
        self.opacity.setSuffix(" %")
        self.opacity.setValue(int(c.get("opacity", 100)))
        f.addRow(tr("Opacité"), self.opacity)
        self.bold = QCheckBox(tr("Texte en gras"))
        self.bold.setChecked(bool(c.get("bold", True)))
        f.addRow(self.bold)
        lay.addLayout(f)
        tip = QLabel(tr("Sur l'aperçu : glissez la bulle pour la placer, tirez son coin pour l'agrandir, "
                        "tirez le rond orange au bout de la pointe pour la diriger où vous voulez, "
                        "double-clic pour revenir ici, clic droit pour la retirer."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.setMinimumWidth(440)
        self.text.textChanged.connect(self.apply)
        self.style.currentIndexChanged.connect(self.apply)
        self.tail.currentIndexChanged.connect(self._tail_chosen)
        self.opacity.valueChanged.connect(self.apply)
        self.bold.toggled.connect(self.apply)
        self.text.setFocus()
        self.apply()

    def _swatch(self, btn, col):
        btn.setStyleSheet("QPushButton { background:%s; color:%s; border:1px solid #888; border-radius:4px;"
                          " padding:3px 10px; }" % (col, best_text(col)))
        btn.setText(col.upper())
        btn.setProperty("color", col)

    def _pick(self, btn):
        col = QColorDialog.getColor(QColor(btn.property("color") or "#FFFFFF"), self, tr("Choisir une couleur"))
        if col.isValid():
            self._swatch(btn, col.name())
            self.apply()

    def _tail_chosen(self):
        self.c["tip"] = None                        # 0.16.1 : pointe tiree a la souris -> remise d'origine
        self.apply()

    def apply(self):
        """Ecrit les choix dans les reglages : la video les montre tout de suite."""
        text = self.text.toPlainText()
        self.c.update({"text": text, "style": self.style.currentData(), "tail": self.tail.currentData(),
                       "bg": self.bg.property("color"), "fg": self.fg.property("color"),
                       "opacity": self.opacity.value(), "bold": self.bold.isChecked(),
                       "enabled": bool(text.strip())})
        self.c.setdefault("corner", "centre")
        self.c.setdefault("size", 30)

    def reject(self):
        self.c.clear()
        self.c.update(self.before)
        super().reject()


class ClockDialog(QDialog):
    """0.18.0 : reglages de l'horloge UTC. Chaque changement se voit tout de suite sur la video ;
    Annuler remet l'horloge comme avant."""

    def __init__(self, c, parent=None):
        super().__init__(parent)
        import copy
        from PySide6.QtWidgets import QFontComboBox
        from .config import DEFAULT_CONFIG
        self.c, self.before = c, copy.deepcopy(c)
        d = dict(DEFAULT_CONFIG["images"]["horloge"], **c)
        self.setWindowTitle(tr("Horloge UTC"))
        lay = QVBoxLayout(self)
        f = QFormLayout()
        self.seconds = QCheckBox(tr("Afficher les secondes"))
        self.seconds.setChecked(bool(d.get("seconds")))
        f.addRow(self.seconds)
        self.local = QCheckBox(tr("Heure locale en dessous"))
        self.local.setChecked(bool(d.get("local", True)))
        f.addRow(self.local)
        self.label = QLineEdit(d.get("local_label", ""))
        place = ((parent.cfg.get("weather") or {}).get("place", "") if parent is not None and
                 hasattr(parent, "cfg") else "") or tr("locale")
        self.label.setPlaceholderText(place)
        self.label.setToolTip(tr("Nom écrit à côté de l'heure locale (vide = la ville de la météo)"))
        f.addRow(tr("Nom de l'heure locale"), self.label)
        self.date = QCheckBox(tr("Afficher la date (UTC)"))
        self.date.setChecked(bool(d.get("date")))
        f.addRow(self.date)
        self.font = QFontComboBox()
        self.font.setCurrentFont(QFont(d.get("font") or "Segoe UI"))
        f.addRow(tr("Police"), self.font)
        self.bold = QCheckBox(tr("Chiffres en gras"))
        self.bold.setChecked(bool(d.get("bold", True)))
        f.addRow(self.bold)
        self.fg = QPushButton()
        self.bg = QPushButton()
        self._swatch(self.fg, d.get("fg") or "#FFFFFF")
        self._swatch(self.bg, d.get("bg") or "#101820")
        self.fg.clicked.connect(lambda: self._pick(self.fg))
        self.bg.clicked.connect(lambda: self._pick(self.bg))
        f.addRow(tr("Couleur des chiffres"), self.fg)
        self.box = QCheckBox(tr("Fond derrière l'horloge"))
        self.box.setChecked(bool(d.get("box", True)))
        f.addRow(self.box)
        f.addRow(tr("Couleur du fond"), self.bg)
        self.opacity = QSpinBox()
        self.opacity.setRange(20, 100)
        self.opacity.setSuffix(" %")
        self.opacity.setValue(int(d.get("opacity", 100)))
        f.addRow(tr("Opacité"), self.opacity)
        lay.addLayout(f)
        tip = QLabel(tr("Sur l'aperçu : glissez l'horloge pour la placer, tirez son coin (ou la molette) pour "
                        "l'agrandir, double-clic pour revenir ici, clic droit pour la retirer."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        lay.addWidget(tip)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.setMinimumWidth(400)
        for w in (self.seconds, self.local, self.date, self.bold, self.box):
            w.toggled.connect(self.apply)
        self.label.textChanged.connect(self.apply)
        self.font.currentFontChanged.connect(self.apply)
        self.opacity.valueChanged.connect(self.apply)
        self.apply()

    _swatch = BubbleDialog._swatch

    def _pick(self, btn):
        col = QColorDialog.getColor(QColor(btn.property("color") or "#FFFFFF"), self, tr("Choisir une couleur"))
        if col.isValid():
            self._swatch(btn, col.name())
            self.apply()

    def apply(self):
        """Ecrit les choix dans les reglages : la video les montre tout de suite."""
        self.label.setEnabled(self.local.isChecked())
        self.bg.setEnabled(self.box.isChecked())
        self.c.update({"enabled": True, "seconds": self.seconds.isChecked(), "local": self.local.isChecked(),
                       "local_label": self.label.text().strip(), "date": self.date.isChecked(),
                       "font": self.font.currentFont().family(), "bold": self.bold.isChecked(),
                       "fg": self.fg.property("color"), "bg": self.bg.property("color"),
                       "box": self.box.isChecked(), "opacity": self.opacity.value()})
        self.c.setdefault("corner", "bas-droite")
        self.c.setdefault("size", 14)

    def reject(self):
        self.c.clear()
        self.c.update(self.before)
        super().reject()


class MorseSpectrum(QWidget):
    """0.19.0 : petit spectre de 300 a 1500 Hz (comme les decodeurs CW sur PC). Clic = decoder cette
    note (fixe) ; double-clic = note automatique. Le trait vert montre la note decodee."""

    def __init__(self, dec, on_pick, on_auto):
        super().__init__()
        self.dec, self.on_pick, self.on_auto = dec, on_pick, on_auto
        self.setMinimumHeight(70)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setToolTip(tr("Spectre du son écouté : cliquez sur un signal pour le décoder, "
                           "double-clic pour revenir à la note automatique"))
        self.lo, self.hi = 300.0, 1500.0

    def _x(self, f):
        return (f - self.lo) / (self.hi - self.lo) * self.width()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#0B1118"))
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#22303C"), 1))
        for f in range(400, 1500, 100):
            x = self._x(f)
            p.drawLine(int(x), 0, int(x), h)
        p.setPen(QColor("#5A6B7A"))
        f8 = QFont()
        f8.setPixelSize(9)
        p.setFont(f8)
        for f in (500, 700, 900, 1100, 1300):
            p.drawText(int(self._x(f)) + 2, h - 3, "%d" % f)
        sp = self.dec.spectrum
        if sp is not None and len(sp[0]):
            fr, db = sp
            top = float(db.max())
            from PySide6.QtGui import QPolygonF
            from PySide6.QtCore import QPointF
            poly = QPolygonF()
            poly.append(QPointF(0, h))
            for f, v in zip(fr, db):
                y = h - 4 - max(0.0, min(1.0, (v - (top - 50)) / 50.0)) * (h - 14)
                poly.append(QPointF(self._x(f), y))
            poly.append(QPointF(w, h))
            p.setPen(QPen(QColor("#5AB4FF"), 1))
            p.setBrush(QColor(90, 180, 255, 70))
            p.drawPolygon(poly)
        x = self._x(self.dec.freq)
        p.setPen(QPen(QColor("#3DDC97"), 2))
        p.drawLine(int(x), 0, int(x), h)
        p.setPen(QColor("#3DDC97"))
        p.drawText(int(x) + 4, 11, ("%d Hz" % round(self.dec.freq)) +
                   ("" if self.dec.fixed_freq else " " + tr("auto")))
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            f = self.lo + ev.position().x() / max(1, self.width()) * (self.hi - self.lo)
            # on se cale sur le pic le plus proche (+-30 Hz)
            sp = self.dec.spectrum
            if sp is not None and len(sp[0]):
                fr, db = sp
                near = (fr > f - 30) & (fr < f + 30)
                if near.any():
                    f = float(fr[near][int(np.argmax(db[near]))])
            self.on_pick(int(round(f)))

    def mouseDoubleClickEvent(self, ev):
        self.on_auto()


class MorseWindow(QDialog):
    """0.19.0 : decodeur morse (CW). Ecoute le son d'un poste, montre le texte decode, la note et la
    vitesse, et regle l'encadre affiche sur la video. Fenetre non bloquante."""

    def __init__(self, win):
        super().__init__(win)
        self.win, self.cfg = win, win.cfg
        self.dec = win.cw
        self.setWindowTitle(tr("Décodeur morse (CW)"))
        self.setModal(False)
        c = self.mc()
        lay = QVBoxLayout(self)
        f = QFormLayout()
        self.channel = QComboBox()
        for ch in self.cfg["audio"]["channels"]:
            self.channel.addItem(ch["label"] + ("" if ch.get("device") else " " + tr("(aucun)")))
        self.channel.setCurrentIndex(max(0, min(self.channel.count() - 1, int(c.get("channel", 0)))))
        self.channel.setToolTip(tr("Son du poste à décoder (celui réglé dans Réglages > Son)"))
        f.addRow(tr("Poste écouté"), self.channel)
        row = QHBoxLayout()
        self.auto = QCheckBox(tr("Automatique"))
        self.auto.setChecked(not c.get("freq"))
        self.auto.setToolTip(tr("La note du signal le plus fort est trouvée toute seule"))
        self.freq = QSpinBox()
        self.freq.setRange(300, 1500)
        self.freq.setSingleStep(10)
        self.freq.setSuffix(" Hz")
        self.freq.setValue(int(c.get("freq") or 700))
        row.addWidget(self.auto)
        row.addWidget(self.freq)
        row.addStretch(1)
        f.addRow(tr("Note"), row)
        self.filter = QComboBox()
        for key, lab in (("large", tr("Large (rapide, signaux forts)")), ("moyen", tr("Moyen")),
                         ("etroit", tr("Étroit (signaux faibles, lent)"))):
            self.filter.addItem(lab, key)
        self.filter.setCurrentIndex(max(0, self.filter.findData(c.get("filter", "moyen"))))
        self.filter.setToolTip(tr("Un filtre étroit sort mieux les signaux faibles du bruit, mais suit moins "
                                  "bien les manipulations très rapides"))
        f.addRow(tr("Filtre"), self.filter)
        lay.addLayout(f)
        self.spectrum = MorseSpectrum(self.dec, self.pick_freq, lambda: self.auto.setChecked(True))
        lay.addWidget(self.spectrum)
        info = QHBoxLayout()
        self.led = QLabel("●")
        self.led.setToolTip(tr("Allumé quand la clé est baissée (signal reçu)"))
        self.stats = QLabel("")
        self.stats.setFont(QFont("Consolas", 10))
        info.addWidget(self.led)
        info.addWidget(self.stats, 1)
        lay.addLayout(info)
        # squelch : en dessous de ce rapport signal / bruit, rien n'est decode (pas de lettres sur le bruit)
        sq = QGridLayout()
        self.bar = QProgressBar()
        self.bar.setRange(0, 40)
        self.bar.setFormat("%v dB")
        self.bar.setMaximumHeight(16)
        self.bar.setToolTip(tr("Signal au-dessus du bruit, en dB. Le décodage ne se fait que quand la barre "
                               "dépasse le squelch."))
        self.squelch = QSlider(Qt.Horizontal)
        self.squelch.setRange(6, 40)
        self.squelch.setValue(int(c.get("squelch_db", morse.SQUELCH_DB)))
        self.squelch.setToolTip(tr("Montez le squelch jusqu'à ce que plus rien ne s'écrive sur le bruit seul"))
        self.sq_label = QLabel("")
        sq.addWidget(QLabel(tr("Signal")), 0, 0)
        sq.addWidget(self.bar, 0, 1)
        sq.addWidget(QLabel(tr("Squelch")), 1, 0)
        sq.addWidget(self.squelch, 1, 1)
        sq.addWidget(self.sq_label, 1, 2)
        lay.addLayout(sq)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        ft = QFont("Consolas", 13)
        ft.setStyleHint(QFont.Monospace)
        ft.setBold(True)
        self.text.setFont(ft)
        self.text.setMinimumHeight(150)
        lay.addWidget(self.text, 1)
        row = QHBoxLayout()
        b_clear = QPushButton(tr("Effacer"))
        b_clear.clicked.connect(self.clear)
        b_copy = QPushButton(tr("Copier"))
        b_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.text.toPlainText()))
        self.b_test = QPushButton(tr("Essai"))
        self.b_test.setToolTip(tr("Envoie un appel CQ en morse dans le décodeur, pour voir s'il marche "
                                  "sans signal sur le poste"))
        self.b_test.clicked.connect(self.test)
        self.b_rec = QPushButton(tr("Enregistrer 30 s"))
        self.b_rec.setToolTip(tr("Enregistre 30 secondes du son écouté dans un fichier WAV sur le bureau, "
                                 "pour l'envoyer à F4GOP et améliorer le décodeur"))
        self.b_rec.clicked.connect(self.record)
        for b in (b_clear, b_copy, self.b_test, self.b_rec):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        # reglages de l'affichage sur la video : a part, dans leur propre fenetre (la fenetre du
        # decodeur reste petite : poste, note, spectre, squelch et texte)
        row = QHBoxLayout()
        self.show_video = QCheckBox(tr("Afficher le texte sur la vidéo"))
        row.addWidget(self.show_video)
        row.addStretch(1)
        b_vid = QPushButton(tr("Réglages de l'affichage..."))
        b_vid.setToolTip(tr("Largeur, lignes, couleurs et opacité du texte sur la vidéo"))
        row.addWidget(b_vid)
        lay.addLayout(row)
        self.video_dlg = QDialog(self)
        self.video_dlg.setWindowTitle(tr("Morse sur la vidéo"))
        vlay = QVBoxLayout(self.video_dlg)
        g = QGroupBox(tr("Sur la vidéo"))
        gf = QFormLayout(g)
        b_vid.clicked.connect(lambda: (self.video_dlg.show(), self.video_dlg.raise_()))
        self.panel = QCheckBox(tr("La fenêtre du décodeur elle-même, comme à l'écran"))
        self.panel.setChecked(bool(c.get("panel", False)))
        gf.addRow(self.panel)
        self.full = QCheckBox(tr("Toute la largeur de l'image"))
        self.full.setToolTip(tr("Bande de texte d'un bord à l'autre ; le coin ou la molette règlent la taille "
                                "du texte"))
        self.full.setChecked(bool(c.get("full", True)))
        gf.addRow(self.full)
        self.lines = QSpinBox()
        self.lines.setRange(1, 6)
        self.lines.setValue(int(c.get("lines", 1)))
        gf.addRow(tr("Lignes"), self.lines)
        self.show_spec = QCheckBox(tr("Afficher le spectre au-dessus du texte"))
        self.show_spec.setChecked(bool(c.get("spectrum", False)))
        gf.addRow(self.show_spec)
        self.show_wpm = QCheckBox(tr("Afficher la vitesse (mots/minute)"))
        self.show_wpm.setChecked(bool(c.get("wpm", True)))
        gf.addRow(self.show_wpm)
        self.fg = QPushButton()
        self.bg = QPushButton()
        self._swatch(self.fg, c.get("fg") or "#FFD24A")
        self._swatch(self.bg, c.get("bg") or "#101820")
        self.fg.clicked.connect(lambda: self._pick(self.fg))
        self.bg.clicked.connect(lambda: self._pick(self.bg))
        gf.addRow(tr("Couleur du texte"), self.fg)
        self.box = QCheckBox(tr("Fond derrière le texte"))
        self.box.setChecked(bool(c.get("box", True)))
        gf.addRow(self.box)
        gf.addRow(tr("Couleur du fond"), self.bg)
        self.opacity = QSpinBox()
        self.opacity.setRange(20, 100)
        self.opacity.setSuffix(" %")
        self.opacity.setValue(int(c.get("opacity", 100)))
        gf.addRow(tr("Opacité"), self.opacity)
        tip = QLabel(tr("Sur l'aperçu : glissez le texte pour le placer, tirez son coin (ou la molette) pour "
                        "l'agrandir, double-clic pour revenir ici, clic droit pour le retirer."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        gf.addRow(tip)
        vlay.addWidget(g)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.video_dlg.close)
        vlay.addWidget(bb)
        self.video_dlg.setMinimumWidth(420)
        self.setMinimumWidth(440)
        self.resize(480, 560)

        self.sync()
        self.channel.currentIndexChanged.connect(self.set_channel)
        self.auto.toggled.connect(self.set_freq)
        self.freq.valueChanged.connect(self.set_freq)
        self.show_video.toggled.connect(lambda on: self.win.toggle_extra("morse", on))
        for w in (self.show_wpm, self.box, self.full, self.show_spec, self.panel):
            w.toggled.connect(self.apply)
        self.lines.valueChanged.connect(self.apply)
        self.opacity.valueChanged.connect(self.apply)
        self.squelch.valueChanged.connect(self.set_squelch)
        self.filter.currentIndexChanged.connect(self.set_filter)
        self.set_squelch(self.squelch.value(), save=False)
        self.freq.setEnabled(not self.auto.isChecked())
        self.recording = False
        self.shown_total = None
        self.testing = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(100)

    _swatch = BubbleDialog._swatch

    def mc(self):
        return self.cfg["images"].setdefault("morse", {})

    def _pick(self, btn):
        col = QColorDialog.getColor(QColor(btn.property("color") or "#FFFFFF"), self, tr("Choisir une couleur"))
        if col.isValid():
            self._swatch(btn, col.name())
            self.apply()

    def sync(self):
        """Case « sur la video » comme le bouton CW de la fenetre principale."""
        self.show_video.blockSignals(True)
        self.show_video.setChecked(bool(self.mc().get("enabled")))
        self.show_video.blockSignals(False)

    def apply(self):
        self.mc().update({"lines": self.lines.value(), "wpm": self.show_wpm.isChecked(),
                          "full": self.full.isChecked(), "spectrum": self.show_spec.isChecked(),
                          "panel": self.panel.isChecked(),
                          "fg": self.fg.property("color"), "bg": self.bg.property("color"),
                          "box": self.box.isChecked(), "opacity": self.opacity.value()})
        self.bg.setEnabled(self.box.isChecked())
        for wd in (self.full, self.show_spec):           # la fenetre a deja son spectre et sa largeur
            wd.setEnabled(not self.panel.isChecked())
        save_config(self.cfg)

    def set_channel(self, i):
        self.mc()["channel"] = int(i)
        self.dec.restart()
        save_config(self.cfg)

    def set_freq(self, *_):
        auto = self.auto.isChecked()
        self.freq.setEnabled(not auto)
        hz = 0 if auto else self.freq.value()
        self.mc()["freq"] = hz
        self.dec.set_freq(hz or None)
        self.dec.restart()
        save_config(self.cfg)

    def set_squelch(self, v, save=True):
        self.dec.squelch_db = float(v)
        self.mc()["squelch_db"] = int(v)
        self.sq_label.setText("%d dB" % v)
        if save:
            save_config(self.cfg)

    def record(self):
        self.dec.start_record(30)
        self.recording = True
        self.rec_t0 = time.time()
        self.b_rec.setEnabled(False)

    def _save_record(self, snd):
        import wave
        from PySide6.QtCore import QStandardPaths
        folder = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation) or os.path.expanduser("~")
        path = os.path.join(folder, "LiveCam_CW_%s.wav" % time.strftime("%Y%m%d_%H%M%S"))
        try:
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(48000)
                import numpy as np
                w.writeframes((np.clip(snd, -1, 1) * 32767).astype("<i2").tobytes())
            self.win.journal.write(tr("Son enregistré : %s") % path)
            QMessageBox.information(self, APP_NAME, tr("Son enregistré (30 s) :\n%s") % path)
        except OSError as e:
            self.win.journal.write(tr("Enregistrement impossible : %s") % e)
        self.b_rec.setText(tr("Enregistrer 30 s"))
        self.b_rec.setEnabled(True)

    def pick_freq(self, hz):
        """Clic sur le spectre : cette note, fixe."""
        self.freq.blockSignals(True)
        self.freq.setValue(max(300, min(1500, hz)))
        self.freq.blockSignals(False)
        if self.auto.isChecked():
            self.auto.setChecked(False)              # appelle set_freq
        else:
            self.set_freq()

    def set_filter(self, *_):
        key = self.filter.currentData() or "moyen"
        self.mc()["filter"] = key
        self.dec.set_filter(key)
        self.dec.restart()
        save_config(self.cfg)

    def clear(self):
        self.dec.reset()
        self.text.clear()
        self.shown_total = None

    def test(self):
        """Fait passer « CQ CQ DE <indicatif> » en morse dans le decodeur, a vitesse reelle."""
        if self.testing and self.testing.is_alive():
            return
        call = (self.cfg.get("callsign") or "F4GOP").upper()
        msg = "CQ CQ DE %s %s K" % (call, call)
        dec = self.dec

        def run():
            import numpy as np
            snd = morse.encode(msg, wpm=22, freq=(dec.fixed_freq or 650), amp=0.3)
            rng = np.random.default_rng()
            snd = np.concatenate([np.zeros(12000, np.float32), snd])
            snd = snd + rng.normal(0, 0.01, len(snd)).astype(np.float32)
            dec.testing = True
            try:
                t0 = time.perf_counter()
                for i in range(0, len(snd), 960):
                    dec.feed(snd[i:i + 960])
                    delay = t0 + (i + 960) / 48000 - time.perf_counter()
                    if delay > 0:
                        time.sleep(delay)
            finally:
                dec.testing = False
        self.testing = threading.Thread(target=run, daemon=True)
        self.dec.restart()
        self.testing.start()

    def refresh(self):
        d = self.dec
        self.spectrum.update()
        if d.total != self.shown_total:
            self.shown_total = d.total
            self.text.setPlainText(d.tail(4000))
            # 0.19.1 : pas sb.setValue(sb.maximum()) : fenetre cachee (incrustee sur la video), le maximum
            # est faux et seule la derniere ligne restait en haut : le texte « partait et revenait »
            self.text.moveCursor(QTextCursor.End)
            self.text.ensureCursorVisible()
        on = bool(d.key)
        acc = (getattr(self.win, "colors", None) or {}).get("accent", "#3DDC97")
        self.led.setStyleSheet("color:%s; font-size:16px;" % (acc if on else "#555555"))
        snr = d.snr_db if d.top > 0 else 0.0
        self.bar.setValue(int(max(0, min(40, snr))))
        open_ = snr >= d.squelch_db
        self.bar.setStyleSheet("QProgressBar::chunk { background:%s; }" % (acc if open_ else "#888888"))
        if self.recording:
            if d.rec_left > 0 and time.time() - self.rec_t0 > 35:     # pas de son (poste sans carte son)
                d.rec_left = 0
            if d.rec_left > 0:
                self.b_rec.setText(tr("Enregistrement... %d s") % (d.rec_left // 48000 + 1))
            else:
                snd = d.take_record()
                if snd is not None:
                    self.recording = False
                    self._save_record(snd)
        heard = d.active
        if heard:
            self.stats.setText(tr("Note %d Hz · %d mots/min") % (round(d.freq), round(d.wpm)))
        else:
            self.stats.setText(tr("Note %d Hz · en attente d'un signal") % round(d.freq))

    def showEvent(self, ev):
        self.dec.listening = True
        self.sync()
        super().showEvent(ev)

    def closeEvent(self, ev):
        self.dec.listening = False
        save_config(self.cfg)
        super().closeEvent(ev)

    def hideEvent(self, ev):
        self.dec.listening = False
        super().hideEvent(ev)


class TwitchLoginDialog(QDialog):
    """0.7.0 : connexion au compte Twitch. L'OM tape son identifiant et son mot de passe sur la page
    officielle de Twitch (jamais dans LiveCam), avec le code affiché ici."""

    def __init__(self, cid, parent=None):
        super().__init__(parent)
        self.cid, self.dev, self.result, self.error, self._stop = cid, None, None, None, False
        self.setWindowTitle(tr("Se connecter à Twitch"))
        lay = QVBoxLayout(self)
        self.msg = QLabel(tr("Connexion à Twitch..."))
        self.msg.setWordWrap(True)
        lay.addWidget(self.msg)
        self.code = QLabel("")
        self.code.setAlignment(Qt.AlignCenter)
        f = QFont()
        f.setPointSize(26)
        f.setBold(True)
        self.code.setFont(f)
        self.code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.code)
        self.open_btn = QPushButton(tr("Ouvrir la page de Twitch"))
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self.open_page)
        lay.addWidget(self.open_btn)
        self.wait = QLabel("")
        self.wait.setProperty("role", "hint")
        self.wait.setWordWrap(True)
        lay.addWidget(self.wait)
        bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.setMinimumWidth(460)
        threading.Thread(target=self._work, daemon=True).start()
        self._shown = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(200)

    def _work(self):
        try:
            self.dev = twitch.start_device(self.cid)
            tok = twitch.wait_login(self.cid, self.dev, stop=lambda: self._stop)
            if tok is None:
                if not self._stop:
                    self.error = tr("le code a expiré : recommencez")
                return
            acc = twitch.account(self.cid, tok["access_token"])
            acc["refresh"] = tok.get("refresh_token", "")
            self.result = acc
        except Exception as e:
            self.error = getattr(e, "message", None) or _net_explain(e)

    def open_page(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        if self.dev:
            QDesktopServices.openUrl(QUrl(self.dev.get("verification_uri") or "https://www.twitch.tv/activate"))

    def _tick(self):
        if self.error:
            self.timer.stop()
            QMessageBox.warning(self, APP_NAME, tr("Connexion à Twitch impossible : %s") % self.error)
            self.reject()
            return
        if self.result:
            self.timer.stop()
            self.accept()
            return
        if self.dev and not self._shown:
            self._shown = True
            self.code.setText(self.dev.get("user_code", ""))
            self.msg.setText(tr("La page de Twitch s'ouvre dans votre navigateur. Connectez-vous avec votre "
                                "identifiant et votre mot de passe Twitch, vérifiez que le code ci-dessous "
                                "est le même, puis cliquez sur « Autoriser ».\n\nLiveCam ne voit jamais votre "
                                "mot de passe : il demande seulement le droit de lire votre clé de stream et "
                                "d'écrire dans le tchat les messages que vous tapez."))
            self.open_btn.setEnabled(True)
            self.wait.setText(tr("En attente de votre accord sur la page de Twitch..."))
            self.open_page()

    def reject(self):
        self._stop = True
        self.timer.stop()
        super().reject()


class TwitchKeyDialog(QDialog):
    """0.7.0 : « Se connecter à Twitch » sans application déclarée chez Twitch : la page de la clé de
    stream s'ouvre dans le navigateur (Twitch y demande l'identifiant et le mot de passe si besoin) ;
    l'OM clique sur « Copier » et LiveCam prend la clé dans le presse-papiers. Seul un texte qui a la
    forme d'une clé Twitch (live_…) est pris, et seulement tant que cette fenêtre est ouverte."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.key = None
        self.setWindowTitle(tr("Se connecter à Twitch"))
        lay = QVBoxLayout(self)
        msg = QLabel(tr("1. La page de Twitch s'ouvre dans votre navigateur. Si Twitch le demande, connectez-vous "
                        "avec votre identifiant et votre mot de passe.\n"
                        "2. Sur la page « Stream », à côté de « Clé de stream principale », cliquez sur « Copier ».\n"
                        "3. LiveCam reçoit la clé tout seul : cette fenêtre se ferme."))
        msg.setWordWrap(True)
        lay.addWidget(msg)
        self.state = QLabel(tr("En attente de la clé copiée sur Twitch..."))
        f = QFont()
        f.setBold(True)
        self.state.setFont(f)
        lay.addWidget(self.state)
        again = QPushButton(tr("Rouvrir la page de Twitch"))
        again.clicked.connect(self.open_page)
        lay.addWidget(again)
        note = QLabel(tr("LiveCam ne voit jamais votre mot de passe : il lit seulement la clé que vous copiez."))
        note.setProperty("role", "hint")
        note.setWordWrap(True)
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Cancel)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.setMinimumWidth(500)
        self.clip = QApplication.clipboard()
        self.before = self.clip.text()                 # ce qui était déjà copié n'est pas pris
        self.clip.dataChanged.connect(self.check)
        self.timer = QTimer(self)                      # au cas où le signal du presse-papiers manque
        self.timer.timeout.connect(self.poll)
        self.timer.start(500)
        QTimer.singleShot(300, self.open_page)

    def open_page(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl(twitch.KEY_PAGE))

    def poll(self):
        t = self.clip.text()
        if t != self.before:
            self.check()

    def check(self):
        t = (self.clip.text() or "").strip()
        self.before = t
        if self.key or not t:
            return
        if twitch.looks_like_key(t):
            self.key = t
            self.timer.stop()
            self.state.setText(tr("Clé Twitch reçue ✓"))
            QTimer.singleShot(800, self.accept)
        else:
            self.state.setText(tr("Ce qui a été copié n'est pas une clé Twitch : cliquez sur « Copier » à côté "
                                  "de la clé de stream."))

    def done(self, r):
        self.timer.stop()
        try:
            self.clip.dataChanged.disconnect(self.check)
        except (RuntimeError, TypeError):
            pass
        super().done(r)


GUIDE = "LiveCam_F4GOP_Installation_%s.pdf"


def guide_path():
    """0.7.1 : le guide PDF dans la langue de LiveCam (français, sinon anglais), à côté du programme."""
    from .config import app_dir
    names = [GUIDE % ("FR" if i18n.current == "fr" else "EN"), GUIDE % "EN", GUIDE % "FR"]
    for base in (app_dir(), getattr(sys, "_MEIPASS", ""), os.path.join(app_dir(), "docs")):
        for n in names:
            p = os.path.join(base, n)
            if base and os.path.isfile(p):
                return p
    return None


def open_guide(parent=None):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    p = guide_path()
    if p and QDesktopServices.openUrl(QUrl.fromLocalFile(p)):
        return True
    url = "https://github.com/%s/blob/main/docs/%s" % (updater.REPO, GUIDE % ("FR" if i18n.current == "fr" else "EN"))
    if not QDesktopServices.openUrl(QUrl(url)):
        QMessageBox.information(parent, APP_NAME, tr("Guide d'installation : %s") % url)
    return False


def _net_explain(e):
    from . import netssl
    return netssl.explain(e)


class SettingsDialog(QDialog):
    def __init__(self, cfg, station, parent=None):
        super().__init__(parent)
        self.cfg, self.station = cfg, station
        self.setWindowTitle(tr("Réglages - ") + APP_NAME)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        tabs.addTab(self.tab_station(), tr("Station"))
        tabs.addTab(self.tab_rigs(), tr("Postes"))
        tabs.addTab(self.tab_cameras(), tr("Caméras"))
        tabs.addTab(self.tab_screen(), tr("Écran"))
        tabs.addTab(self.tab_audio(), tr("Son"))
        tabs.addTab(self.tab_twitch(), tr("Twitch"))
        tabs.addTab(self.tab_extras(), tr("Météo et images"))
        tabs.addTab(self.tab_ticker(), tr("Bandeau défilant"))
        tabs.addTab(self.tab_emotes(), tr("Réactions"))
        tabs.addTab(self.tab_frame(), tr("Contour"))
        tabs.addTab(self.tab_appearance(), tr("Apparence"))
        info = QLabel(tr("Fichier de réglages : ") + config_path())
        info.setProperty("role", "hint")
        lay.addWidget(info)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    # ---------------------------------------------------------------- onglets
    def tab_station(self):
        w = QWidget()
        f = QFormLayout(w)
        self.e_call = QLineEdit(self.cfg["callsign"])
        self.e_loc = QLineEdit(self.cfg["locator"])
        self.c_demo = QCheckBox(tr("Postes simulés (pour essayer sans radio)"))
        self.c_demo.setChecked(bool(self.cfg.get("demo_rigs")))
        f.addRow(tr("Indicatif"), self.e_call)
        f.addRow(tr("Locator"), self.e_loc)
        from . import i18n
        self.c_lang = QComboBox()
        self.c_lang.addItem(tr("Automatique (langue du système)"), "auto")
        for code, name in i18n.LANGUAGES:
            self.c_lang.addItem(name, code)
        self.c_lang.setCurrentIndex(max(0, self.c_lang.findData(self.cfg.get("language", "auto"))))
        f.addRow(tr("Langue"), self.c_lang)
        f.addRow("", self.c_demo)
        self.c_upd = QCheckBox(tr("Vérifier les mises à jour au démarrage (GitHub)"))
        self.c_upd.setChecked(bool(self.cfg.get("check_updates", True)))
        f.addRow("", self.c_upd)
        b = QPushButton(tr("Vérifier maintenant"))
        b.clicked.connect(lambda: self.parent().check_updates(manual=True) if self.parent() else None)
        f.addRow("", b)
        g = QPushButton(tr("Guide d'installation (PDF)"))
        g.clicked.connect(lambda: open_guide(self))
        f.addRow("", g)
        lab = QLabel(tr("Version %s  ·  github.com/%s") % (VERSION, updater.REPO))
        lab.setProperty("role", "hint")
        f.addRow("", lab)
        return w

    def tab_rigs(self):
        w = QTabWidget()                    # 0.8.0 : un onglet par poste (3 postes)
        w.setDocumentMode(True)
        self.rig_w = []
        for i, rig in enumerate(self.cfg["rigs"]):
            g = QGroupBox(tr("Poste %d") % (i + 1))
            f = QFormLayout(g)
            brand, model, _ = rigs.find_model(rig.get("brand"), rig.get("model"))
            d = {"enabled": QCheckBox(tr("Utiliser ce poste")), "label": QLineEdit(rig["label"]),
                 "brand": QComboBox(), "model": QComboBox(), "port": QComboBox(), "baud": QComboBox(),
                 "rtscts": QCheckBox(tr("Contrôle de flux RTS/CTS")), "civ": QLineEdit(str(rig.get("civ") or "")),
                 "host": QLineEdit(rig.get("host") or ""), "tcp": QSpinBox(),
                 "force": QCheckBox(tr("Passer par Hamlib au lieu de la méthode directe")),
                 "method": QLabel(""),
                 "s9_raw": QSpinBox(), "max_raw": QSpinBox(), "form": f}
            d["enabled"].setChecked(rig["enabled"])
            for b in rigs.CATALOG:                  # « Autres (serveur deja lance) » traduit a l'affichage
                d["brand"].addItem(tr(b), b)
            d["brand"].setCurrentIndex(max(0, d["brand"].findData(brand)))
            d["brand"].setMaxVisibleItems(20)
            d["model"].setMaxVisibleItems(20)
            self._fill_models(d, brand, model)
            d["force"].setChecked(bool(rig.get("force_hamlib")))
            d["method"].setWordWrap(True)
            d["port"].setEditable(True)
            d["port"].setMinimumWidth(260)
            fill_com_ports(d["port"], rig["port"])
            d["baud"].addItems([str(b) for b in BAUDS])
            d["baud"].setCurrentText(str(rig["baud"]))
            d["rtscts"].setChecked(bool(rig.get("rtscts")))
            d["civ"].setPlaceholderText("94")
            d["civ"].setMaxLength(2)
            d["civ"].setFixedWidth(60)
            d["host"].setPlaceholderText("127.0.0.1")
            d["tcp"].setRange(0, 65535)
            d["tcp"].setValue(int(rig.get("tcp") or 0))
            d["tcp"].setSpecialValueText(tr("par défaut"))
            for k in ("s9_raw", "max_raw"):
                d[k].setRange(1, 9999)
                d[k].setValue(int(rig[k]))
            f.addRow(d["enabled"])
            f.addRow(tr("Nom affiché"), d["label"])
            self._rig_power_rows(f, d, rig)              # 0.13.0 : antenne et puissance dans le bandeau
            f.addRow(tr("Marque"), d["brand"])
            f.addRow(tr("Modèle"), d["model"])
            f.addRow(d["method"])
            f.addRow(d["force"])
            refresh = QPushButton(tr("Actualiser"))
            refresh.setToolTip(tr("Relire les ports présents sur le PC"))
            refresh.clicked.connect(lambda _=False, cb=d["port"]: fill_com_ports(cb, port_name(cb.currentText())))
            row = QHBoxLayout()
            row.addWidget(d["port"], 1)
            row.addWidget(refresh)
            f.addRow(tr("Port COM"), row)
            f.addRow(tr("Vitesse"), d["baud"])
            f.addRow(d["rtscts"])
            civ_row = QHBoxLayout()
            civ_row.addWidget(d["civ"])
            civ_hint = QLabel(tr("hexadécimal, ex. 94 pour l'IC-7300"))
            civ_hint.setProperty("role", "hint")
            civ_row.addWidget(civ_hint, 1)
            f.addRow(tr("Adresse CI-V"), civ_row)
            f.addRow(tr("Adresse du serveur"), d["host"])
            f.addRow(tr("Port réseau"), d["tcp"])
            d["net_hint"] = QLabel("")
            d["net_hint"].setProperty("role", "hint")
            d["net_hint"].setWordWrap(True)
            f.addRow(d["net_hint"])
            f.addRow(tr("Valeur brute S9"), d["s9_raw"])
            f.addRow(tr("Valeur brute max"), d["max_raw"])
            d["brand"].currentIndexChanged.connect(lambda i, dd=d: self._rig_brand(dd, dd["brand"].itemData(i)))
            d["model"].currentIndexChanged.connect(
                lambda _i, dd=d: self._rig_model(dd, dd["model"].currentData(), apply_defaults=True))
            d["force"].toggled.connect(lambda _on, dd=d: self._rig_force(dd))
            self._rig_model(d, model, apply_defaults=False)
            page = QWidget()
            pv = QVBoxLayout(page)
            pv.addWidget(g)
            pv.addStretch(1)
            w.addTab(page, "%s · %s" % (tr("Poste %d") % (i + 1), rig["label"]) if rig.get("enabled")
                     else tr("Poste %d") % (i + 1))
            self.rig_w.append(d)
        outer = QWidget()
        v = QVBoxLayout(outer)
        v.addWidget(w, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("rigctld.exe (Hamlib %s) :") % rigs.HAMLIB_VERSION))
        self.rigctld_edit = QLineEdit(self.cfg.get("rigctld_path", ""))
        found = rigs.find_rigctld()
        self.rigctld_edit.setPlaceholderText(tr("trouvé automatiquement : %s") % found if found
                                             else tr("introuvable - relancez build_exe.bat ou indiquez le chemin"))
        row.addWidget(self.rigctld_edit, 1)
        pick = QPushButton(tr("Parcourir..."))
        pick.clicked.connect(lambda: self.rigctld_edit.setText(
            QFileDialog.getOpenFileName(self, tr("Choisir rigctld.exe"), "", "rigctld (rigctld*)")[0]
            or self.rigctld_edit.text()))
        row.addWidget(pick)
        v.addLayout(row)
        tip = QLabel(tr("Liste des postes : Hamlib %s (%d postes). Méthode directe pour les postes "
                     "intégrés, sinon LiveCam lance rigctld tout seul.") % (rigs.HAMLIB_VERSION, len(rigs.HAMLIB)))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        v.addWidget(tip)
        return outer

    def _rig_power_rows(self, f, d, rig):
        d["antenna"] = QLineEdit(rig.get("antenna") or "")
        d["antenna"].setMaxLength(30)
        d["antenna"].setPlaceholderText(tr("ex. Dipôle 40 m (vide = pas affichée)"))
        f.addRow(tr("Antenne"), d["antenna"])
        d["power_auto"] = QCheckBox(tr("Lue sur le poste"))
        d["power_auto"].setChecked(bool(rig.get("power_auto", True)))
        d["power"] = QSpinBox()
        d["power"].setRange(0, 2000)
        d["power"].setSuffix(" W")
        d["power"].setSpecialValueText(tr("pas affichée"))
        d["power"].setValue(int(float(rig.get("power") or 0)))
        d["power"].setToolTip(tr("Puissance affichée si le poste ne la donne pas"))
        row = QHBoxLayout()
        row.addWidget(d["power_auto"])
        hint = QLabel(tr("sinon :"))
        hint.setProperty("role", "hint")
        row.addWidget(hint)
        row.addWidget(d["power"])
        row.addStretch(1)
        f.addRow(tr("Puissance"), row)
        d["power_max"] = QSpinBox()
        d["power_max"].setRange(1, 2000)
        d["power_max"].setSuffix(" W")
        d["power_max"].setValue(int(float(rig.get("power_max") or 100)))
        row = QHBoxLayout()
        row.addWidget(d["power_max"])
        hint = QLabel(tr("pour les Icom et Hamlib, qui donnent la puissance en %"))
        hint.setProperty("role", "hint")
        hint.setWordWrap(True)
        row.addWidget(hint, 1)
        f.addRow(tr("Puissance max du poste"), row)

    def _fill_models(self, d, brand, current=None):
        d["model"].blockSignals(True)
        d["model"].clear()
        for m, state in rigs.CATALOG.get(brand, {}).items():
            d["model"].addItem(tr(m) if state == "Stable" else "%s (%s)" % (tr(m), state), m)
        i = d["model"].findData(current) if current else 0
        d["model"].setCurrentIndex(max(0, i))
        d["model"].blockSignals(False)

    def _rig_force(self, d):
        """Bascule methode directe / Hamlib : l'echelle du S-metre n'est pas la meme."""
        self._rig_model(d, d["model"].currentData(), apply_defaults=False)
        _, _, info = rigs.find_model(d["brand"].currentData(), d["model"].currentData(), d["force"].isChecked())
        d["s9_raw"].setValue(int(info["s9"]))
        d["max_raw"].setValue(int(info["max"]))

    def _rig_brand(self, d, brand):
        self._fill_models(d, brand)
        self._rig_model(d, d["model"].currentData(), apply_defaults=True)

    def _rig_model(self, d, model, apply_defaults):
        """Montre les champs utiles a la famille du poste ; remplit les valeurs par defaut."""
        brand = d["brand"].currentData()
        if not model:
            return
        native = (brand, model) in rigs.NATIVE
        _, _, info = rigs.find_model(brand, model, d["force"].isChecked() and native)
        proto = info["proto"]
        d["force"].setVisible(native)
        if proto == "hamlib_auto":
            d["method"].setText(tr("Méthode : Hamlib, modèle n° %s - rigctld est lancé automatiquement%s")
                                % (info["hamlib"], "" if info.get("state") == "Stable"
                                   else tr(" (pilote Hamlib « %s »)") % info.get("state")))
        elif proto in ("hamlib", "flrig"):
            d["method"].setText(tr("Méthode : serveur %s déjà lancé sur ce PC ou le réseau") % proto)
        else:
            d["method"].setText(tr("Méthode : directe (intégrée à LiveCam)"))
        d["method"].setProperty("role", "hint")
        d["method"].style().unpolish(d["method"])
        d["method"].style().polish(d["method"])
        serial_ = proto in rigs.SERIAL_PROTOS
        f = d["form"]
        for wdg, show in ((d["port"], serial_), (d["baud"], serial_), (d["rtscts"], serial_),
                          (d["civ"], proto == "civ"), (d["host"], not serial_), (d["tcp"], not serial_),
                          (d["net_hint"], not serial_)):
            row = self._form_row_of(f, wdg)
            if row is not None:
                f.setRowVisible(row, show)
        if proto == "hamlib":
            d["net_hint"].setText(tr("Lancez rigctld (Hamlib) avec votre poste, par exemple :\n"
                                  "rigctld -m <numéro du modèle> -r COM5 -s 38400"))
        elif proto == "flrig":
            d["net_hint"].setText(tr("Lancez flrig et réglez-y votre poste ; LiveCam lit flrig."))
        if apply_defaults:
            if serial_:
                d["baud"].setCurrentText(str(info.get("baud", 38400)))
            if proto == "civ":
                d["civ"].setText("%02X" % info.get("civ", 0x94))
            if not serial_:
                d["host"].setText(info.get("host", "127.0.0.1"))
                d["tcp"].setValue(int(info.get("tcp", 0)))
            d["s9_raw"].setValue(int(info["s9"]))
            d["max_raw"].setValue(int(info["max"]))
            names = {m for models in rigs.CATALOG.values() for m in models}
            cur = d["label"].text().strip()
            if (not cur or cur in names or cur in {"TS-890"}) and brand != rigs.SERVERS_BRAND:
                d["label"].setText(model)

    @staticmethod
    def _form_row_of(form, widget):
        """Numero de la ligne d'un QFormLayout qui contient widget (directement ou dans un layout)."""
        for r in range(form.rowCount()):
            for role in (QFormLayout.FieldRole, QFormLayout.SpanningRole):
                it = form.itemAt(r, role)
                if it is None:
                    continue
                if it.widget() is widget:
                    return r
                lay = it.layout()
                if lay is not None:
                    for k in range(lay.count()):
                        if lay.itemAt(k).widget() is widget:
                            return r
        return None

    def tab_cameras(self):
        w = QWidget()
        v = QVBoxLayout(w)
        help_ = QLabel(tr("Webcam USB, carte de capture, caméra virtuelle : choisir dans la liste.\n"
                       "Caméra IP / Wi-Fi : taper son adresse (rtsp://... ou http://...).\n"
                       "'test' = mire de test.  Vide = caméra non utilisée."))
        help_.setProperty("role", "hint")
        v.addWidget(help_)
        found = ["%d - %s" % (i, n) for i, n in list_cameras()]
        if not found:
            found = ["0", "1", "2"]
        self.cam_w = []
        cols = QHBoxLayout()                # 0.8.0 : 3 cameras cote a cote
        v.addLayout(cols)
        for cam in self.cfg["cameras"]:
            g = QGroupBox(cam["name"])
            f = QFormLayout(g)
            d = {"name": QLineEdit(cam["name"]), "source": QComboBox(), "res": QComboBox(),
                 "fps": QComboBox(), "mirror": QCheckBox(tr("Effet miroir"))}
            d["source"].setEditable(True)
            d["source"].addItems([""] + found + ["test"])
            src = str(cam["source"])
            match = [x for x in found if x.split(" - ")[0] == src]
            d["source"].setCurrentText(match[0] if match else src)
            d["res"].addItems(CAM_RES)
            d["res"].setCurrentText("%sx%s" % (cam["width"], cam["height"]))
            d["fps"].addItems(["15", "30", "60"])
            d["fps"].setCurrentText(str(cam["fps"]))
            d["mirror"].setChecked(bool(cam.get("mirror")))
            f.addRow(tr("Nom"), d["name"])
            f.addRow(tr("Source"), d["source"])
            f.addRow(tr("Résolution"), d["res"])
            f.addRow(tr("Images/s"), d["fps"])
            f.addRow(d["mirror"])
            cols.addWidget(g)
            self.cam_w.append(d)
        v.addStretch(1)
        return w

    def tab_screen(self):
        w = QWidget()
        f = QFormLayout(w)
        sc = self.cfg["screen"]
        self.s_enabled = QCheckBox(tr("Capturer l'écran du PC"))
        self.s_enabled.setChecked(bool(sc.get("enabled")))
        self.s_mon = QComboBox()
        for i, mw, mh in list_monitors():
            self.s_mon.addItem(tr("Écran %d (%dx%d)") % (i, mw, mh), i)
        self.s_mon.addItem(tr("Mire de test"), "test")
        idx = self.s_mon.findData(sc.get("monitor"))
        self.s_mon.setCurrentIndex(max(0, idx))
        self.s_crop = [QSpinBox() for _ in range(4)]
        for sp, val in zip(self.s_crop, sc.get("crop", [0, 0, 0, 0])):
            sp.setRange(0, 10000)
            sp.setValue(int(val))
        crop = QHBoxLayout()
        for lab, sp in zip(("x", "y", tr("largeur"), tr("hauteur")), self.s_crop):
            crop.addWidget(QLabel(lab))
            crop.addWidget(sp)
        self.s_fps = QComboBox()
        self.s_fps.addItems(["5", "10", "15", "30"])
        self.s_fps.setCurrentText(str(sc.get("fps", 15)))
        f.addRow(self.s_enabled)
        f.addRow(tr("Écran"), self.s_mon)
        f.addRow(tr("Zone (0 = tout)"), crop)
        f.addRow(tr("Images/s"), self.s_fps)
        tip = QLabel(tr("Astuce : pour montrer seulement la cascade de WSJT-X ou du logiciel SDR,\n"
                     "indiquez la zone de l'écran où se trouve sa fenetre."))
        tip.setProperty("role", "hint")
        f.addRow(tip)
        return w

    def tab_audio(self):
        w = QWidget()
        f = QFormLayout(w)
        devices = audio_mod.list_input_devices()
        if audio_mod.sd is None:
            f.addRow(QLabel(tr("Module sounddevice indisponible : pas de son.")))
        self.a_w = []
        for ch in self.cfg["audio"]["channels"]:
            name = QLineEdit(ch["label"])
            dev = QComboBox()
            dev.addItems([tr("(aucun)")] + devices)
            dev.setCurrentText(ch.get("device") or tr("(aucun)"))
            row = QHBoxLayout()
            row.addWidget(name, 1)
            row.addWidget(dev, 3)
            f.addRow(row)
            self.a_w.append((name, dev))
        self.a_delay = QSpinBox()
        self.a_delay.setRange(0, 2000)
        self.a_delay.setSuffix(" ms")
        self.a_delay.setValue(int(self.cfg["stream"].get("audio_delay_ms", 100)))
        f.addRow(tr("Retard du son"), self.a_delay)
        tip = QLabel(tr("Le son des postes Kenwood arrive par le cable USB : périphérique 'USB Audio CODEC'.\n"
                     "Retard du son : à augmenter si les lèvres bougent après la voix."))
        tip.setProperty("role", "hint")
        f.addRow(tip)
        return w

    def tab_twitch(self):
        w = QWidget()
        f = QFormLayout(w)
        st = self.cfg["stream"]
        self.t_server = QLineEdit(st["server"])
        self.t_key = QLineEdit(st.get("key", ""))
        self.t_key.setEchoMode(QLineEdit.Password)
        show = QCheckBox(tr("Afficher"))
        show.toggled.connect(lambda on: self.t_key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        key_row = QHBoxLayout()
        key_row.addWidget(self.t_key, 1)
        key_row.addWidget(show)
        self.t_res = QComboBox()
        self.t_res.addItems(RESOLUTIONS)
        self.t_res.setCurrentText(st["resolution"])
        self.t_fps = QComboBox()
        self.t_fps.addItems(["30", "60"])
        self.t_fps.setCurrentText(str(st["fps"]))
        self.t_rate = QSpinBox()
        self.t_rate.setRange(500, 8000)
        self.t_rate.setSingleStep(250)
        self.t_rate.setSuffix(" kbps")
        self.t_rate.setValue(int(st["bitrate"]))
        self.t_enc = QComboBox()
        self.t_enc.addItem(tr("Automatique"), "auto")
        avail = self.station.encoders or []
        for k, name in ENCODER_NAMES.items():
            ok = (k in avail) if avail else True
            self.t_enc.addItem(name + ("" if ok else "  (indisponible)"), k)
        self.t_enc.setCurrentIndex(max(0, self.t_enc.findData(st.get("encoder", "auto"))))
        self.t_preset = QComboBox()
        self.t_preset.addItems(X264_PRESETS)
        self.t_preset.setCurrentText(st.get("x264_preset", "veryfast"))
        # 0.7.0 : compte Twitch (la clé de stream est lue toute seule)
        self.tw_acc = dict(st.get("twitch") or {})
        self.tw_label = QLabel()
        self.tw_btn = QPushButton()
        self.tw_btn.clicked.connect(self.twitch_login_logout)
        acc_row = QHBoxLayout()
        acc_row.addWidget(self.tw_label, 1)
        acc_row.addWidget(self.tw_btn)
        self.show_twitch_account()
        self.t_key.textChanged.connect(lambda _t: self.show_twitch_account())
        # 0.22.3 : cle tapee ou collee a la main : elle n'est plus remplacee par celle du compte connecte
        self.t_key.textEdited.connect(lambda t: self.tw_acc.update(keep_key=bool(t.strip())))
        f.addRow(tr("Compte Twitch"), acc_row)
        self.t_chat = QLineEdit(self.cfg["chat"].get("channel", ""))        # 0.22.0
        self.t_chat.setPlaceholderText(tr("Nom de votre chaîne Twitch (vide = pas de tchat)"))
        f.addRow(tr("Chaîne du tchat"), self.t_chat)
        f.addRow(tr("Serveur"), self.t_server)
        f.addRow(tr("Clé de stream"), key_row)
        f.addRow(tr("Résolution"), self.t_res)
        f.addRow(tr("Images/s"), self.t_fps)
        f.addRow(tr("Débit vidéo"), self.t_rate)
        f.addRow(tr("Encodeur"), self.t_enc)
        f.addRow(tr("Préréglage x264"), self.t_preset)
        tip = QLabel(tr("Se connecter à Twitch : LiveCam affiche un code, vous l'acceptez sur la page de Twitch, et la "
                        "clé de stream se remplit toute seule.\n"
                        "La clé peut aussi être collée à la main (Twitch > Tableau de bord créateur > Paramètres > Stream).\n"
                     "Sans carte graphique reconnue : 1280x720, 30 i/s, 4500 kbps, veryfast.\n"
                     "Avec NVENC / AMF / QuickSync : 1920x1080 possible, 6000 kbps."))
        tip.setProperty("role", "hint")
        f.addRow(tip)
        return w

    def show_twitch_account(self):
        name = self.tw_acc.get("name") or self.tw_acc.get("login")
        if not twitch.client_id(self.cfg):
            # 0.7.0 : sans application déclarée chez Twitch : page de Twitch + clé copiée (presse-papiers)
            ok = twitch.looks_like_key(self.t_key.text())
            self.tw_label.setText(tr("Clé de stream enregistrée ✓") if ok else
                                  tr("Clé de stream à vérifier") if self.t_key.text().strip() else tr("Non connecté"))
            self.tw_btn.setText(tr("Se connecter à Twitch"))
        elif self.tw_acc.get("refresh") and name:
            self.tw_label.setText(tr("Connecté : %s") % name)
            self.tw_btn.setText(tr("Se déconnecter"))
        else:
            self.tw_label.setText(tr("Non connecté") + (tr(" (connexion expirée)") if name else ""))
            self.tw_btn.setText(tr("Se connecter à Twitch"))

    def twitch_login_logout(self):
        if self.tw_acc.get("refresh"):
            if QMessageBox.question(self, APP_NAME, tr("Se déconnecter du compte Twitch ? La clé de stream "
                                    "reste enregistrée.")) != QMessageBox.Yes:
                return
            self.tw_acc.update({"refresh": "", "login": "", "name": "", "user_id": ""})
            self.show_twitch_account()
            return
        if not twitch.client_id(self.cfg):
            dlg = TwitchKeyDialog(self)
            if dlg.exec() == QDialog.Accepted and dlg.key:
                self.t_server.setText(self.t_server.text().strip() or "rtmp://live.twitch.tv/app")
                self.t_key.setText(dlg.key)
                self.show_twitch_account()
            return
        dlg = TwitchLoginDialog(twitch.client_id(self.cfg), self)
        if dlg.exec() == QDialog.Accepted and dlg.result:
            acc = dlg.result
            self.tw_acc.update({k: acc[k] for k in ("refresh", "login", "name", "user_id")})
            self.t_server.setText(self.t_server.text().strip() or "rtmp://live.twitch.tv/app")
            old = self.t_key.text().strip()
            keep = bool(old) and old != acc["key"] and QMessageBox.question(
                self, APP_NAME, tr("La clé de stream enregistrée n'est pas celle du compte %s.\n\n"
                                   "La remplacer ? Répondez Non si vos directs passent sur une autre chaîne "
                                   "(radio-club...).") % (acc["name"] or acc["login"])) != QMessageBox.Yes
            self.tw_acc["keep_key"] = keep
            if not keep:
                self.t_key.setText(acc["key"])
            self.show_twitch_account()

    def tab_extras(self):
        w = QWidget()
        lay = QHBoxLayout(w)
        col1, col2 = QVBoxLayout(), QVBoxLayout()
        lay.addLayout(col1, 1)
        lay.addLayout(col2, 1)
        wc, ic = self.cfg["weather"], self.cfg["images"]

        def slider(value, lo, hi, suffix):
            sp = QSpinBox()
            sp.setRange(lo, hi)
            sp.setValue(int(value))
            sp.setSuffix(suffix)
            return sp


        def corner_combo(value):
            cb = QComboBox()
            for k, lab in CORNERS:
                cb.addItem(lab, k)
            cb.setCurrentIndex(max(0, cb.findData(value)))
            return cb

        # ---- meteo
        g = QGroupBox(tr("Météo"))
        f = QFormLayout(g)
        self.w_enabled = QCheckBox(tr("Afficher la météo sur la vidéo"))
        self.w_enabled.setChecked(bool(wc.get("enabled")))
        f.addRow(self.w_enabled)
        self.w_place = QLineEdit(wc.get("place", ""))
        self.w_place.setPlaceholderText("Flers")
        find = QPushButton(tr("Rechercher"))
        find.clicked.connect(self._w_search)
        row = QHBoxLayout()
        row.addWidget(self.w_place, 1)
        row.addWidget(find)
        f.addRow(tr("Ville"), row)
        self.w_lat, self.w_lon = QDoubleSpinBox(), QDoubleSpinBox()
        for sp, rng in ((self.w_lat, 90), (self.w_lon, 180)):
            sp.setRange(-rng, rng)
            sp.setDecimals(4)
        self.w_lat.setValue(float(wc.get("lat") or 0))
        self.w_lon.setValue(float(wc.get("lon") or 0))
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("lat.")))
        row.addWidget(self.w_lat)
        row.addWidget(QLabel(tr("lon.")))
        row.addWidget(self.w_lon)
        f.addRow(tr("Position"), row)
        loc_btn = QPushButton(tr("Utiliser mon locator"))
        loc_btn.clicked.connect(self._w_from_locator)
        f.addRow("", loc_btn)
        self.w_corner = corner_combo(wc.get("corner", "haut-gauche"))
        f.addRow(tr("Emplacement"), self.w_corner)
        self.w_opacity = slider(wc.get("opacity", 100), 30, 100, " %")
        f.addRow(tr("Opacité du fond"), self.w_opacity)
        # 0.15.0 : couleur de l'ecriture de la meteo
        self.w_color = wc.get("text_color", "") or ""
        self.w_color_btn = QPushButton()
        self.w_color_btn.setFixedWidth(160)
        self.w_color_btn.clicked.connect(self._w_pick_color)
        w_color_reset = QPushButton(tr("D'origine"))
        w_color_reset.setToolTip(tr("Revenir aux couleurs d'origine (blanc et bleu clair)"))
        w_color_reset.clicked.connect(lambda: self._w_set_color(""))
        row = QHBoxLayout()
        row.addWidget(self.w_color_btn)
        row.addWidget(w_color_reset)
        row.addStretch(1)
        f.addRow(tr("Couleur de l'écriture"), row)
        self._w_set_color(self.w_color)
        show = wc.get("show", {})
        self.w_show = {}
        grid = QGridLayout()
        for i, (k, lab, default) in enumerate((("sky", tr("Temps (icône)"), True), ("temp", tr("Température"), True),
                                               ("wind", tr("Vent"), True), ("pressure", tr("Pression"), True),
                                               ("humidity", tr("Humidité"), False))):
            cb = QCheckBox(lab)
            cb.setChecked(bool(show.get(k, default)))
            grid.addWidget(cb, i // 2, i % 2)
            self.w_show[k] = cb
        f.addRow(tr("Afficher"), grid)
        tip = QLabel(tr("Source : Open-Meteo (gratuit, sans inscription). Mise à jour toutes les 15 minutes."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        f.addRow(tip)
        col1.addWidget(g)
        col1.addStretch(1)

        # ---- image fixe
        def file_row(edit, folder=False):
            b = QPushButton(tr("Parcourir..."))
            def pick():
                if folder:
                    d = QFileDialog.getExistingDirectory(self, tr("Choisir le dossier d'images"), edit.text())
                else:
                    d, _ = QFileDialog.getOpenFileName(self, tr("Choisir une image"), edit.text(),
                                                       "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
                if d:
                    edit.setText(d)
            b.clicked.connect(pick)
            r = QHBoxLayout()
            r.addWidget(edit, 1)
            r.addWidget(b)
            return r

        g = QGroupBox(tr("Image fixe (logo, carte QSL, photo...)"))
        f = QFormLayout(g)
        lg = ic["logo"]
        self.l_path = QLineEdit(lg.get("path", ""))
        f.addRow(tr("Image"), file_row(self.l_path))
        self.l_corner = corner_combo(lg.get("corner", "bas-droite"))
        f.addRow(tr("Emplacement"), self.l_corner)
        self.l_size = slider(lg.get("size", 15), 3, 90, tr(" % de la largeur"))
        f.addRow(tr("Taille"), self.l_size)
        self.l_opacity = slider(lg.get("opacity", 100), 10, 100, " %")
        f.addRow(tr("Opacité"), self.l_opacity)
        col2.addWidget(g)

        g = QGroupBox(tr("Diaporama (fait défiler les images d'un dossier)"))
        f = QFormLayout(g)
        sl = ic["slideshow"]
        self.s_folder = QLineEdit(sl.get("folder", ""))
        f.addRow(tr("Dossier"), file_row(self.s_folder, folder=True))
        self.s_interval = slider(sl.get("interval", 10), 2, 600, " s")
        f.addRow(tr("Chaque image"), self.s_interval)
        self.s_corner = corner_combo(sl.get("corner", "bas-gauche"))
        f.addRow(tr("Emplacement"), self.s_corner)
        self.s_size = slider(sl.get("size", 25), 5, 90, tr(" % de la largeur"))
        f.addRow(tr("Taille"), self.s_size)
        col2.addWidget(g)

        g = QGroupBox(tr("Écran de pause"))
        f = QFormLayout(g)
        pz = ic["pause"]
        self.p_logo = QLineEdit(pz.get("logo") or pz.get("path") or "")
        self.p_logo.setPlaceholderText(tr("vide = l'indicatif de la station en grand"))
        f.addRow(tr("Logo ou image"), file_row(self.p_logo))
        self.p_text1 = QLineEdit(pz.get("text1", tr("Je reviens dans quelques minutes")))
        self.p_text1.setPlaceholderText(tr("vide = pas de texte"))
        f.addRow(tr("Texte"), self.p_text1)
        self.p_text2 = QLineEdit(pz.get("text2", tr("73 et merci de votre patience")))
        self.p_text2.setPlaceholderText(tr("vide = pas de texte"))
        f.addRow(tr("Texte (2e ligne)"), self.p_text2)
        col2.addWidget(g)
        tip = QLabel(tr("Les boutons Météo, Image, Diapo et Pause de la fenêtre principale\n"
                     "affichent ou retirent chaque élément, même pendant le direct."))
        tip.setProperty("role", "hint")
        col2.addWidget(tip)
        col2.addStretch(1)
        return w

    def tab_ticker(self):
        """0.9.0 : bandeau de texte defilant, une couleur par message."""
        tc = self.cfg.setdefault("ticker", {})
        self.tk = {"bg": tc.get("bg", "#101820"), "sep_color": tc.get("sep_color", "#3DDC97")}
        w = QWidget()
        v = QVBoxLayout(w)
        self.tk_enabled = QCheckBox(tr("Afficher le bandeau défilant sur la vidéo"))
        self.tk_enabled.setChecked(bool(tc.get("enabled")))
        v.addWidget(self.tk_enabled)

        def swatch(btn, col):
            btn.setStyleSheet("QPushButton { background:%s; color:%s; border:1px solid #888; border-radius:4px;"
                              " padding:3px 10px; }" % (col, best_text(col)))
            btn.setText(col.upper())
            btn.setProperty("color", col)

        def pick(btn):
            col = QColorDialog.getColor(QColor(btn.property("color") or "#FFFFFF"), self, tr("Choisir une couleur"))
            if col.isValid():
                swatch(btn, col.name())

        g = QGroupBox(tr("Messages (ils défilent les uns après les autres)"))
        grid = QGridLayout(g)
        grid.addWidget(QLabel(tr("Afficher")), 0, 0)
        grid.addWidget(QLabel(tr("Texte")), 0, 1)
        grid.addWidget(QLabel(tr("Couleur")), 0, 2)
        msgs = list(tc.get("messages") or [])
        defaults = ("#FFFFFF", "#FFBF00", "#3DDC97", "#5AB4FF", "#FF6B6B")
        self.tk_rows = []
        for i in range(5):
            m = msgs[i] if i < len(msgs) else {}
            on = QCheckBox()
            on.setChecked(bool(m.get("on", True)))
            ed = QLineEdit(m.get("text", ""))
            ed.setPlaceholderText(tr("Message %d, par ex. « QRV 20 m FT8 ce soir »") % (i + 1) if i == 0
                                  else tr("Message %d") % (i + 1))
            b = QPushButton()
            swatch(b, m.get("color") or defaults[i])
            b.clicked.connect(lambda _=False, bb=b: pick(bb))
            grid.addWidget(on, i + 1, 0, Qt.AlignCenter)
            grid.addWidget(ed, i + 1, 1)
            grid.addWidget(b, i + 1, 2)
            self.tk_rows.append((on, ed, b))
        grid.setColumnStretch(1, 1)
        v.addWidget(g)

        g = QGroupBox(tr("Présentation"))
        f = QFormLayout(g)
        self.tk_pos = QComboBox()
        self.tk_pos.addItem(tr("En bas, au-dessus du bandeau des postes"), "bas")
        self.tk_pos.addItem(tr("En haut de l'image"), "haut")
        self.tk_pos.setCurrentIndex(max(0, self.tk_pos.findData(tc.get("position", "bas"))))
        f.addRow(tr("Emplacement"), self.tk_pos)
        self.tk_bg = QPushButton()
        swatch(self.tk_bg, self.tk["bg"])
        self.tk_bg.clicked.connect(lambda: pick(self.tk_bg))
        f.addRow(tr("Couleur du fond"), self.tk_bg)
        self.tk_opacity = QSpinBox()
        self.tk_opacity.setRange(0, 100)
        self.tk_opacity.setSuffix(" %")
        self.tk_opacity.setValue(int(tc.get("opacity", 80)))
        f.addRow(tr("Opacité du fond"), self.tk_opacity)
        self.tk_sep = QPushButton()
        swatch(self.tk_sep, self.tk["sep_color"])
        self.tk_sep.clicked.connect(lambda: pick(self.tk_sep))
        f.addRow(tr("Couleur du séparateur ◆ et du filet"), self.tk_sep)
        self.tk_size = QSpinBox()
        self.tk_size.setRange(16, 80)
        self.tk_size.setSuffix(" px")
        self.tk_size.setValue(int(tc.get("size", 34)))
        f.addRow(tr("Taille du texte (en 1080p)"), self.tk_size)
        self.tk_speed = QComboBox()
        for k, lab in (("lent", tr("Lente")), ("normal", tr("Normale")), ("rapide", tr("Rapide"))):
            self.tk_speed.addItem(lab, k)
        self.tk_speed.setCurrentIndex(max(0, self.tk_speed.findData(tc.get("speed", "normal"))))
        f.addRow(tr("Vitesse"), self.tk_speed)
        self.tk_bold = QCheckBox(tr("Texte en gras"))
        self.tk_bold.setChecked(bool(tc.get("bold", True)))
        f.addRow(self.tk_bold)
        v.addWidget(g)
        tip = QLabel(tr("Le bouton Bandeau de la fenêtre principale affiche ou retire le bandeau, même pendant le direct."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        v.addWidget(tip)
        v.addStretch(1)
        return w

    def tab_emotes(self):
        """0.10.0 : reactions animees (boutons de la fenetre principale)."""
        ec = self.cfg.setdefault("emotes", {})
        w = QWidget()
        v = QVBoxLayout(w)
        g = QGroupBox(tr("Réactions animées"))
        f = QFormLayout(g)
        self.em_side = QComboBox()
        for k, lab in emotes.SIDES:
            self.em_side.addItem(lab, k)
        self.em_side.setCurrentIndex(max(0, self.em_side.findData(ec.get("side", "droite"))))
        f.addRow(tr("Elles montent"), self.em_side)
        self.em_size = QSpinBox()
        self.em_size.setRange(30, 300)
        self.em_size.setSingleStep(10)
        self.em_size.setSuffix(" %")
        self.em_size.setValue(int(ec.get("size", 100)))
        f.addRow(tr("Taille"), self.em_size)
        self.em_count = QSpinBox()
        self.em_count.setRange(1, 10)
        self.em_count.setValue(int(ec.get("count", 3)))
        f.addRow(tr("Émoticônes par clic"), self.em_count)
        v.addWidget(g)
        icons = QHBoxLayout()
        for key, label in emotes.EMOTES:
            lab = QLabel()
            lab.setPixmap(emotes.icon(key, 40))
            lab.setToolTip(label)
            icons.addWidget(lab)
        icons.addStretch(1)
        v.addLayout(icons)
        tip = QLabel(tr("Dans la fenêtre principale, un clic sur un bouton d'émoticône (sous Météo, Image…, ou Ctrl+1 à Ctrl+7) "
                        "fait monter l'émoticône sur l'image pendant 4 secondes, en aperçu comme en direct."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        v.addWidget(tip)
        v.addStretch(1)
        return w

    def tab_frame(self):
        """0.11.0 : contour decoratif autour de l'image du direct."""
        from .config import DEFAULT_CONFIG
        fc = dict(DEFAULT_CONFIG["frame"], **(self.cfg.get("frame") or {}))
        w = QWidget()
        v = QVBoxLayout(w)
        self.fr_enabled = QCheckBox(tr("Afficher un contour autour de l'image du direct"))
        self.fr_enabled.setChecked(bool(fc.get("enabled")))
        v.addWidget(self.fr_enabled)

        def swatch(btn, col):
            btn.setStyleSheet("QPushButton { background:%s; color:%s; border:1px solid #888; border-radius:4px;"
                              " padding:3px 10px; }" % (col, best_text(col)))
            btn.setText(col.upper())
            btn.setProperty("color", col)

        def pick(btn):
            col = QColorDialog.getColor(QColor(btn.property("color") or "#FFFFFF"), self, tr("Choisir une couleur"))
            if col.isValid():
                swatch(btn, col.name())
                self._fr_preview()

        g = QGroupBox(tr("Contour"))
        f = QFormLayout(g)
        self.fr_style = QComboBox()
        for k, lab in cadres.STYLES:
            self.fr_style.addItem(lab, k)
        self.fr_style.setCurrentIndex(max(0, self.fr_style.findData(fc.get("style", "filet"))))
        f.addRow(tr("Style"), self.fr_style)
        self.fr_color = QPushButton()
        swatch(self.fr_color, fc.get("color") or "#3DDC97")
        self.fr_color.clicked.connect(lambda: pick(self.fr_color))
        f.addRow(tr("Couleur (sauf cadre doré et guirlande)"), self.fr_color)
        self.fr_bg = QPushButton()
        swatch(self.fr_bg, fc.get("bg") or "#0A1018")
        self.fr_bg.clicked.connect(lambda: pick(self.fr_bg))
        f.addRow(tr("Couleur des coins (coins arrondis)"), self.fr_bg)
        self.fr_size = QSpinBox()
        self.fr_size.setRange(20, 300)
        self.fr_size.setSingleStep(10)
        self.fr_size.setSuffix(" %")
        self.fr_size.setValue(int(fc.get("size", 100)))
        f.addRow(tr("Épaisseur"), self.fr_size)
        self.fr_opacity = QSpinBox()
        self.fr_opacity.setRange(10, 100)
        self.fr_opacity.setSingleStep(10)
        self.fr_opacity.setSuffix(" %")
        self.fr_opacity.setValue(int(fc.get("opacity", 100)))
        f.addRow(tr("Opacité"), self.fr_opacity)
        v.addWidget(g)
        self.fr_prev = QLabel()
        self.fr_prev.setFixedSize(320, 180)
        v.addWidget(self.fr_prev)
        for sig in (self.fr_style.currentIndexChanged, self.fr_size.valueChanged, self.fr_opacity.valueChanged):
            sig.connect(lambda *_: self._fr_preview())
        self._fr_preview()
        tip = QLabel(tr("Le contour entoure l'image au-dessus du bandeau des postes. Le style Morse écrit votre "
                        "indicatif en points et traits tout autour. Le bouton Contour de la fenêtre principale "
                        "l'affiche ou le retire, même pendant le direct."))
        tip.setProperty("role", "hint")
        tip.setWordWrap(True)
        v.addWidget(tip)
        v.addStretch(1)
        return w

    def _frame_values(self):
        return {"style": self.fr_style.currentData(), "color": self.fr_color.property("color"),
                "bg": self.fr_bg.property("color"), "size": self.fr_size.value(),
                "opacity": self.fr_opacity.value()}

    def _fr_preview(self):
        try:
            self.fr_prev.setPixmap(cadres.preview(self._frame_values(), 320, 180,
                                                  self.cfg.get("callsign") or "73"))
        except Exception:
            pass

    def _w_set_color(self, col):
        """Couleur de l'ecriture de la meteo ('' = couleurs d'origine)."""
        self.w_color = col or ""
        shown = self.w_color or "#FFFFFF"
        self.w_color_btn.setText(self.w_color.upper() if self.w_color else tr("D'origine (blanc)"))
        self.w_color_btn.setStyleSheet("background:%s; color:%s; border:1px solid #777; border-radius:4px; padding:4px;"
                                       % (shown, best_text(shown)))

    def _w_pick_color(self):
        col = QColorDialog.getColor(QColor(self.w_color or "#FFFFFF"), self, tr("Choisir une couleur"))
        if col.isValid():
            self._w_set_color(col.name())

    def _w_search(self):
        name = self.w_place.text().strip()
        if not name:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = weather_mod.geocode(name)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, APP_NAME, tr("Recherche impossible (internet ?) :\n%s") % e)
            return
        QApplication.restoreOverrideCursor()
        if not res:
            QMessageBox.information(self, APP_NAME, tr("Aucune ville trouvée pour « %s ».") % name)
            return
        label, lat, lon, short = res[0]
        if len(res) > 1:
            from PySide6.QtWidgets import QInputDialog
            labels = [r[0] for r in res]
            choice, ok = QInputDialog.getItem(self, APP_NAME, tr("Plusieurs villes trouvées :"), labels, 0, False)
            if not ok:
                return
            label, lat, lon, short = res[labels.index(choice)]
        self.w_place.setText(short)
        self.w_lat.setValue(lat)
        self.w_lon.setValue(lon)

    def _w_from_locator(self):
        ll = weather_mod.locator_to_latlon(self.e_loc.text())
        if ll:
            self.w_lat.setValue(ll[0])
            self.w_lon.setValue(ll[1])
            self.w_place.setText(self.e_loc.text().strip().upper())

    def tab_appearance(self):
        ap = self.cfg.setdefault("appearance", {})
        custom = {"bg": "#202020", "text": "#E6E6E6", "accent": "#3DDC97", "auto_text": True}
        custom.update(ap.get("custom", {}))
        self.ap = {"theme": ap.get("theme", "Système (Windows)"),
                   "custom": custom,
                   "freq_color": ap.get("freq_color", ""),
                   "freq_in_window": ap.get("freq_in_window", True),
                   "freq_in_stream": ap.get("freq_in_stream", True),
                   "call_color": ap.get("call_color", ""),
                   "loc_color": ap.get("loc_color", ""),
                   "band_active_only": ap.get("band_active_only", False)}
        w = QWidget()
        h = QHBoxLayout(w)
        left = QVBoxLayout()
        h.addLayout(left, 1)

        g = QGroupBox(tr("Couleurs du programme"))
        f = QFormLayout(g)
        self.ap_theme = QComboBox()
        for name in list(THEMES) + [CUSTOM]:          # nom traduit, cle francaise dans les reglages
            self.ap_theme.addItem(tr(name), name)
        self._set_theme_combo(self.ap["theme"])
        self.ap_theme.currentIndexChanged.connect(lambda i: self._ap_theme_changed(self.ap_theme.itemData(i)))
        f.addRow(tr("Thème"), self.ap_theme)
        self.ap_btn = {}
        for key, label in (("bg", tr("Fond")), ("text", tr("Texte")), ("accent", tr("Boutons / accent"))):
            b = QPushButton()
            b.setFixedWidth(160)
            b.clicked.connect(lambda _=False, k=key: self._ap_pick(k))
            if key == "text":
                row = QHBoxLayout()
                row.addWidget(b)
                self.ap_auto = QCheckBox(tr("automatique"))
                self.ap_auto.setChecked(bool(self.ap["custom"].get("auto_text", True)))
                self.ap_auto.setToolTip(tr("Le texte prend tout seul la couleur la plus lisible sur le fond"))
                self.ap_auto.toggled.connect(self._ap_auto_toggled)
                row.addWidget(self.ap_auto)
                row.addStretch(1)
                f.addRow(label, row)
            else:
                f.addRow(label, b)
            self.ap_btn[key] = b
        tip = QLabel(tr("Changer une couleur passe le thème en « Personnalisé ».\n"
                     "Les textes et l'accent sont toujours rendus lisibles sur le fond."))
        tip.setProperty("role", "hint")
        f.addRow(tip)
        left.addWidget(g)

        g = QGroupBox(tr("Fréquence"))
        f = QFormLayout(g)
        self.ap_freq_btn = QPushButton()
        self.ap_freq_btn.setFixedWidth(160)
        self.ap_freq_btn.clicked.connect(lambda: self._ap_pick("freq"))
        f.addRow(tr("Couleur de la fréquence"), self.ap_freq_btn)
        self.ap_in_win = QCheckBox(tr("dans la fenêtre du programme"))
        self.ap_in_win.setChecked(self.ap["freq_in_window"])
        self.ap_in_stream = QCheckBox(tr("dans le bandeau du direct"))
        self.ap_in_stream.setChecked(self.ap["freq_in_stream"])
        for cb in (self.ap_in_win, self.ap_in_stream):
            cb.toggled.connect(self._ap_refresh)
            f.addRow(cb)
        left.addWidget(g)

        g = QGroupBox(tr("Indicatif et locator (bandeau du direct et écran de pause)"))
        f = QFormLayout(g)
        self.ap_call_btn = QPushButton()
        self.ap_call_btn.setFixedWidth(160)
        self.ap_call_btn.clicked.connect(lambda: self._ap_pick("call"))
        f.addRow(tr("Couleur de l'indicatif"), self.ap_call_btn)
        self.ap_loc_btn = QPushButton()
        self.ap_loc_btn.setFixedWidth(160)
        self.ap_loc_btn.clicked.connect(lambda: self._ap_pick("loc"))
        f.addRow(tr("Couleur du locator"), self.ap_loc_btn)
        self.ap_one_rig = QCheckBox(tr("Bandeau du direct : seulement le poste actif"))
        self.ap_one_rig.setToolTip(tr("Avec 2 ou 3 postes : une seule ligne (le poste qui émet ou qui vient de "
                                      "changer), pour laisser plus de place à l'image"))
        self.ap_one_rig.setChecked(bool(self.ap.get("band_active_only")))
        self.ap_one_rig.toggled.connect(lambda on: self.ap.__setitem__("band_active_only", on))
        f.addRow(self.ap_one_rig)
        left.addWidget(g)
        reset = QPushButton(tr("Revenir aux couleurs d'origine"))
        reset.clicked.connect(self._ap_reset)
        left.addWidget(reset)
        left.addStretch(1)

        right = QVBoxLayout()
        self.ap_preview = AppearancePreview(self)
        right.addWidget(self.ap_preview)
        right.addStretch(1)
        h.addLayout(right)
        self._ap_refresh()
        return w

    def _ap_current(self):
        return theme_colors(self.ap) or system_colors(QApplication.instance())

    def _ap_to_custom(self):
        """Passe en Personnalise en partant des couleurs affichees."""
        if self.ap["theme"] != CUSTOM:
            cur = self._ap_current()
            self.ap["custom"].update({"bg": cur["bg"], "text": cur["text"], "accent": cur["accent"]})
            self.ap["theme"] = CUSTOM
            self.ap_theme.blockSignals(True)
            self._set_theme_combo(CUSTOM)
            self.ap_theme.blockSignals(False)

    def _ap_auto_toggled(self, on):
        self._ap_to_custom()
        self.ap["custom"]["auto_text"] = on
        self._ap_refresh()

    def _set_theme_combo(self, name):
        i = self.ap_theme.findData(name)
        self.ap_theme.setCurrentIndex(max(0, i))

    def _ap_theme_changed(self, name):
        self.ap["theme"] = name
        if name == CUSTOM and not self.ap.get("custom"):
            self.ap["custom"] = {"bg": "#202020", "text": "#E6E6E6", "accent": "#3DDC97"}
        self._ap_refresh()

    def _ap_pick(self, key):
        band_keys = {"call": ("call_color", "#E8EEF5"), "loc": ("loc_color", "#7D8A99")}
        if key == "freq":
            start = QColor(self.ap["freq_color"] or "#FFBF00")
        elif key in band_keys:
            k, default = band_keys[key]
            start = QColor(self.ap.get(k) or default)
        else:
            start = QColor(self._ap_current()[key])
        col = QColorDialog.getColor(start, self, tr("Choisir une couleur"))
        if not col.isValid():
            return
        if key == "freq":
            self.ap["freq_color"] = col.name()
        elif key in band_keys:
            self.ap[band_keys[key][0]] = col.name()
        else:
            self._ap_to_custom()
            self.ap["custom"][key] = col.name()
            if key == "text":                   # couleur choisie a la main
                self.ap["custom"]["auto_text"] = False
                self.ap_auto.blockSignals(True)
                self.ap_auto.setChecked(False)
                self.ap_auto.blockSignals(False)
        self._ap_refresh()

    def _ap_reset(self):
        self.ap.update({"theme": "Système (Windows)", "freq_color": "",
                        "freq_in_window": True, "freq_in_stream": True, "call_color": "", "loc_color": ""})
        self.ap["custom"]["auto_text"] = True
        self.ap_auto.setChecked(True)
        self._set_theme_combo("Système (Windows)")
        self.ap_in_win.setChecked(True)
        self.ap_in_stream.setChecked(True)
        self._ap_refresh()

    def _ap_refresh(self, *_):
        self.ap["freq_in_window"] = self.ap_in_win.isChecked()
        self.ap["freq_in_stream"] = self.ap_in_stream.isChecked()
        c = self._ap_current()

        def paint(btn, hexcol, text=None):
            fg = best_text(hexcol)              # texte du bouton toujours lisible
            btn.setText(text or hexcol.upper())
            btn.setStyleSheet("background:%s; color:%s; border:1px solid #777; border-radius:4px; padding:4px;"
                              % (hexcol, fg))
        for key, b in self.ap_btn.items():
            paint(b, c[key])
        self.ap_auto.setVisible(self.ap["theme"] == CUSTOM)
        self.ap_btn["text"].setEnabled(not (self.ap["theme"] == CUSTOM and self.ap["custom"].get("auto_text", True)))
        if self.ap["freq_color"]:
            paint(self.ap_freq_btn, self.ap["freq_color"])
        else:
            paint(self.ap_freq_btn, c["text"], tr("Normale (texte)"))
        paint(self.ap_call_btn, self.ap["call_color"] or "#E8EEF5",
              None if self.ap["call_color"] else tr("D'origine (blanc)"))
        paint(self.ap_loc_btn, self.ap["loc_color"] or "#7D8A99",
              None if self.ap["loc_color"] else tr("D'origine (gris)"))
        self.ap_preview.set_colors(c, self.ap)

    # ---------------------------------------------------------------- validation
    def accept(self):
        cfg = self.cfg
        cfg["callsign"] = self.e_call.text().strip().upper() or "F4GOP"
        cfg["language"] = self.c_lang.currentData()
        cfg["locator"] = self.e_loc.text().strip().upper()
        cfg["demo_rigs"] = self.c_demo.isChecked()
        cfg["check_updates"] = self.c_upd.isChecked()
        for rig, d in zip(cfg["rigs"], self.rig_w):
            civ = d["civ"].text().strip().upper()
            rig.update({"enabled": d["enabled"].isChecked(), "label": d["label"].text().strip(),
                        "brand": d["brand"].currentData(), "model": d["model"].currentData(),
                        "force_hamlib": d["force"].isChecked() and
                        (d["brand"].currentData(), d["model"].currentData()) in rigs.NATIVE,
                        "civ": civ if all(c in "0123456789ABCDEF" for c in civ) else "",
                        "host": d["host"].text().strip(), "tcp": d["tcp"].value(),
                        "port": port_name(d["port"].currentText()),
                        "baud": int(d["baud"].currentText()), "rtscts": d["rtscts"].isChecked(),
                        "s9_raw": d["s9_raw"].value(), "max_raw": d["max_raw"].value(),
                        "antenna": d["antenna"].text().strip(), "power_auto": d["power_auto"].isChecked(),
                        "power": d["power"].value(), "power_max": d["power_max"].value()})
        cfg["rigctld_path"] = self.rigctld_edit.text().strip()
        for cam, d in zip(cfg["cameras"], self.cam_w):
            src = d["source"].currentText().strip()
            dev = cam.get("device_name", "")
            if " - " in src and src.split(" - ")[0].isdigit():
                src, dev = src.split(" - ", 1)            # 0.8.2 : on retient aussi le nom de la webcam
            elif not src.isdigit():
                dev = ""
            cw, ch = d["res"].currentText().split("x")
            cam.update({"device_name": dev, "name": d["name"].text().strip() or cam["name"], "source": src,
                        "width": int(cw), "height": int(ch), "fps": int(d["fps"].currentText()),
                        "mirror": d["mirror"].isChecked()})
        sc = cfg["screen"]
        sc["enabled"] = self.s_enabled.isChecked()
        sc["monitor"] = self.s_mon.currentData()
        sc["crop"] = [sp.value() for sp in self.s_crop]
        sc["fps"] = int(self.s_fps.currentText())
        for ch, (name, dev) in zip(cfg["audio"]["channels"], self.a_w):
            ch["label"] = name.text().strip() or ch["label"]
            ch["device"] = "" if dev.currentText() == tr("(aucun)") else dev.currentText()
        st = cfg["stream"]
        st["audio_delay_ms"] = self.a_delay.value()
        st["server"] = self.t_server.text().strip()
        st["key"] = self.t_key.text().strip()
        st["twitch"] = dict(st.get("twitch") or {}, **self.tw_acc)
        cfg["chat"]["channel"] = tchat.channel_name(self.t_chat.text())
        st["resolution"] = self.t_res.currentText()
        st["fps"] = int(self.t_fps.currentText())
        st["bitrate"] = self.t_rate.value()
        st["encoder"] = self.t_enc.currentData()
        st["x264_preset"] = self.t_preset.currentText()
        self.cfg["appearance"] = dict(self.ap)
        wc = cfg["weather"]
        wc.update({"enabled": self.w_enabled.isChecked(), "place": self.w_place.text().strip(),
                   "lat": self.w_lat.value(), "lon": self.w_lon.value(),
                   "corner": self.w_corner.currentData(), "opacity": self.w_opacity.value(),
                   "text_color": self.w_color,
                   "show": {k: cb.isChecked() for k, cb in self.w_show.items()}})
        ic = cfg["images"]
        ic["logo"].update({"path": self.l_path.text().strip(), "corner": self.l_corner.currentData(),
                           "size": self.l_size.value(), "opacity": self.l_opacity.value()})
        ic["slideshow"].update({"folder": self.s_folder.text().strip(), "interval": self.s_interval.value(),
                                "corner": self.s_corner.currentData(), "size": self.s_size.value()})
        ic["pause"]["path"] = ""
        ic["pause"]["logo"] = self.p_logo.text().strip()
        ic["pause"]["text1"] = self.p_text1.text().strip()
        ic["pause"]["text2"] = self.p_text2.text().strip()
        cfg["ticker"] = {"enabled": self.tk_enabled.isChecked(), "position": self.tk_pos.currentData(),
                         "bg": self.tk_bg.property("color"), "opacity": self.tk_opacity.value(),
                         "sep_color": self.tk_sep.property("color"), "size": self.tk_size.value(),
                         "speed": self.tk_speed.currentData(), "bold": self.tk_bold.isChecked(),
                         "messages": [{"text": ed.text().strip(), "color": b.property("color"),
                                       "on": on.isChecked()} for on, ed, b in self.tk_rows]}
        cfg.setdefault("emotes", {}).update({"side": self.em_side.currentData(), "size": self.em_size.value(),
                                             "count": self.em_count.value()})
        cfg.setdefault("frame", {}).update(self._frame_values(), enabled=self.fr_enabled.isChecked())
        super().accept()


class AppearancePreview(QWidget):
    """Apercu immediat des couleurs : fenetre du programme et bandeau du direct."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(330, 170)
        self.c, self.ap = None, None

    def set_colors(self, c, ap):
        self.c, self.ap = c, ap
        self.update()

    def paintEvent(self, ev):
        if not self.c:
            return
        c, ap = self.c, self.ap
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        bg, txt, acc = QColor(c["bg"]), QColor(c["text"]), QColor(c["accent"])
        p.fillRect(self.rect(), bg)
        p.setPen(QColor(c["muted"]))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(8, 4, 300, 16), Qt.AlignLeft, tr("Aperçu - fenêtre du programme"))
        fw = freq_color(ap, "window", c["bg"]) or txt
        fs = freq_color(ap, "stream") or QColor(232, 238, 245)
        f = QFont("Segoe UI")
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.setPen(acc)
        p.drawText(QRectF(10, 26, 90, 30), Qt.AlignVCenter, "TS-890")
        m = QFont("Consolas")
        m.setStyleHint(QFont.Monospace)
        m.setPixelSize(26)
        m.setBold(True)
        p.setFont(m)
        p.setPen(fw)
        p.drawText(QRectF(96, 26, 230, 30), Qt.AlignVCenter, "3.733.000")
        b = QRectF(10, 62, 150, 22)
        p.setPen(acc)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(b, 4, 4)
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(b, Qt.AlignCenter, tr("Bouton"))
        p.fillRect(QRectF(0, 96, 330, 74), QColor(STREAM_BAND_BG))
        p.fillRect(QRectF(0, 96, 330, 2), QColor(61, 220, 151))
        f.setPixelSize(16)
        p.setFont(f)
        p.setPen(band_color(ap, "call_color") or QColor(232, 238, 245))
        p.drawText(QRectF(10, 100, 100, 24), Qt.AlignVCenter, "F4GOP")
        fl = QFont("Segoe UI")
        fl.setPixelSize(10)
        fl.setLetterSpacing(QFont.AbsoluteSpacing, 2)
        p.setFont(fl)
        p.setPen(band_color(ap, "loc_color") or QColor(125, 138, 153))
        p.drawText(QRectF(10, 122, 100, 14), Qt.AlignVCenter, "IN98QR")
        m.setPixelSize(24)
        p.setFont(m)
        p.setPen(fs)
        p.drawText(QRectF(110, 104, 210, 28), Qt.AlignVCenter, "3.733.000")
        f.setPixelSize(10)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(125, 138, 153))
        p.drawText(QRectF(10, 145, 300, 20), Qt.AlignVCenter, tr("Aperçu - bandeau du direct"))
        p.end()
