# -*- coding: utf-8 -*-
"""0.20.0 : « Ma carte QSL » : carte de 14 x 9 cm faite avec l'image de la camera ou une image
importee, et un bandeau rempli avec l'heure UTC, la frequence et le mode lus sur le poste."""
import os
import re
import time

from PySide6.QtCore import QMarginsF, QPointF, QRectF, QSizeF, QStandardPaths, Qt, QTimer
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPageSize, QPainter, QPdfWriter, QPixmap)
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog, QFormLayout, QGridLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton,
                               QVBoxLayout)

from . import i18n
from .config import APP_NAME, save_config
from .extras import IMG_EXT
from .i18n import tr
from .overlay import fmt_power
from .theme import band_color, best_text, mix

W, H = 1400.0, 900.0            # unites du dessin : 1 mm = 10
PHOTO_H = 640.0                 # hauteur de la photo, le bandeau est en dessous
CARD_MM = (140.0, 90.0)
CARD_PX = (1654, 1063)          # 14 x 9 cm a 300 points par pouce
ZOOM_MAX = 4.0
FOND = QColor("#0D1219")
VERT = QColor("#3DDC91")
JAUNE = QColor("#FFFF00")
BLANC = QColor("#FFFFFF")
GRIS = QColor("#B8C4D0")
GRIS2 = QColor("#9FB0C0")
TRAIT = QColor("#2A3440")


# ---------------------------------------------------------------- contact
def qso_mode(mode):
    """Mode lu sur le poste -> mode ecrit sur une QSL (CW-R -> CW) ; LSB et USB restent ecrits comme sur le poste."""
    m = (mode or "").strip().upper()
    if m.startswith("CW"):
        return "CW"
    if m.startswith(("RTTY", "FSK")):
        return "RTTY"
    return m


def fmt_mhz(freq):
    """14250000 -> « 14,250 » (point decimal hors du francais, de l'allemand, de l'espagnol et de l'italien)."""
    if not freq:
        return ""
    t = "%.3f" % (freq / 1e6)
    return t if i18n.current == "en" else t.replace(".", ",")


def rig_line(rig):
    """« TS-890S, 100 W, Loop 82,50 m » : ce que le bandeau du direct montre deja."""
    parts = [rig.get("label") or "", fmt_power(rig.get("power")) if rig.get("power") else "",
             rig.get("antenna") or ""]
    return ", ".join(p for p in parts if p)


def file_name(call, his, date, utc):
    """Nom propose pour le fichier (sans / ni : , interdits par Windows)."""
    parts = ["QSL", call, his, date, utc]
    parts = [re.sub(r"[^0-9A-Za-z-]+", "-", p or "").strip("-") for p in parts]
    return "_".join(p for p in parts if p)


# ---------------------------------------------------------------- dessin
def photo_rects(iw, ih, frame):
    """Place de la photo : (rectangle source, rectangle sur la carte).
    frame : x, y (0 a 1) = partie gardee, zoom >= 1, whole = image entiere."""
    if frame.get("whole"):
        k = min(W / iw, PHOTO_H / ih)
        w, h = iw * k, ih * k
        return QRectF(0, 0, iw, ih), QRectF((W - w) / 2, (PHOTO_H - h) / 2, w, h)
    k = max(W / iw, PHOTO_H / ih) * max(1.0, min(ZOOM_MAX, float(frame.get("zoom", 1.0))))
    sw, sh = W / k, PHOTO_H / k
    return QRectF((iw - sw) * frame.get("x", 0.5), (ih - sh) * frame.get("y", 0.3), sw, sh), \
        QRectF(0, 0, W, PHOTO_H)


def _font(px, bold=False):
    f = QFont("Segoe UI")
    f.setStyleHint(QFont.SansSerif)
    f.setPixelSize(max(1, int(round(px))))
    f.setBold(bold)
    return f


def _text(p, rect, text, px, color, bold=False, align=Qt.AlignLeft):
    """Une ligne, ecrite plus petit si elle ne tient pas en largeur. -> largeur ecrite"""
    f = _font(px, bold)
    w = QFontMetricsF(f).horizontalAdvance(text)
    if w > rect.width():
        px = px * rect.width() / w * 0.99
        f = _font(px, bold)
        w = QFontMetricsF(f).horizontalAdvance(text)
    p.setFont(f)
    p.setPen(color)
    p.drawText(rect, align | Qt.AlignVCenter, text)
    return w


def draw_card(p, w, h, data, photo, frame, call_color=None, loc_color=None, bg=None, call=None, accent=None, text=None):
    """Dessine la carte sur w x h (image de l'apercu, fichier image ou page PDF).
    call_color, loc_color : couleurs du bandeau du direct ; bg, call, accent, text : celles choisies pour
    la carte (0.21.0), qui passent avant."""
    fond, vert = bg or FOND, accent or VERT
    c_call, c_his, c_loc = call or call_color or JAUNE, call or JAUNE, accent or loc_color or VERT
    c_text, gris, gris2, trait = BLANC, GRIS, GRIS2, TRAIT
    if bg or text:                      # textes discrets et trait : entre le texte et le fond choisis
        c_text = text or BLANC
        gris, gris2, trait = mix(c_text, fond, 0.22), mix(c_text, fond, 0.35), mix(fond, c_text, 0.2)
    p.save()
    p.scale(w / W, h / H)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.fillRect(QRectF(0, 0, W, H), fond)
    if photo is not None and not photo.isNull():
        src, dst = photo_rects(photo.width(), photo.height(), frame)
        if frame.get("whole"):          # autour de l'image entiere : la meme image, floue et sombre
            blur = photo.scaled(24, 11, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            blur = blur.scaled(700, 320, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.drawImage(QRectF(0, 0, W, PHOTO_H), blur)
            p.fillRect(QRectF(0, 0, W, PHOTO_H), QColor(0, 0, 0, 120))
        # image reduite d'abord a la bonne taille : plus nette que la reduction faite par drawImage
        k = dst.width() * w / W / src.width()
        if k < 0.7:
            part = photo.copy(src.toRect())
            part = part.scaled(int(dst.width() * w / W), int(dst.height() * h / H),
                               Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            p.drawImage(dst, part)
        else:
            p.drawImage(dst, photo, src)
    else:
        _text(p, QRectF(100, 0, W - 200, PHOTO_H), data.get("no_photo", ""), 40, gris, align=Qt.AlignHCenter)

    p.fillRect(QRectF(0, PHOTO_H, W, H - PHOTO_H), fond)
    p.fillRect(QRectF(0, PHOTO_H, W, 5), vert)
    p.fillRect(QRectF(470, PHOTO_H + 5, 2, H - PHOTO_H), trait)
    # station
    _text(p, QRectF(48, 664, 390, 124), data["call"], 112, c_call, True)
    _text(p, QRectF(48, 790, 390, 40), data["locator"], 30, c_loc, True)
    _text(p, QRectF(48, 832, 390, 36), data["name"], 24, gris)
    # contact
    x0, x1 = 514.0, 1352.0
    n = _text(p, QRectF(x0, 664, 500, 48), tr("QSO confirmé avec") + " ", 32, c_text, True)
    _text(p, QRectF(x0 + n, 664, x1 - x0 - n, 48), data["his"], 32, c_his, True)
    cols = [(tr("Date"), data["date"]), ("UTC", data["utc"]), ("MHz", data["mhz"]),
            (tr("Mode"), data["mode"]), ("RST", data["rst"])]
    fb, fs = QFontMetricsF(_font(37, True)), QFontMetricsF(_font(21))
    widths = [max(fb.horizontalAdvance(v), fs.horizontalAdvance(t), 60) for t, v in cols]
    room = x1 - x0 - 4 * 24
    k = min(1.0, room / sum(widths))
    gap = (x1 - x0 - sum(widths) * k) / 4
    x = x0
    for (t, v), cw in zip(cols, widths):
        _text(p, QRectF(x, 726, cw * k + 1, 30), t, 21, gris2)
        _text(p, QRectF(x, 754, cw * k + 1, 50), v, 37, c_text, True)
        x += cw * k + gap
    # le message garde sa place a droite, le materiel prend le reste
    mw = min(400.0, QFontMetricsF(_font(24, True)).horizontalAdvance(data["message"]) + 2)
    _text(p, QRectF(x1 - mw, 826, mw, 40), data["message"], 24, vert, True, Qt.AlignRight)
    _text(p, QRectF(x0, 826, x1 - x0 - mw - 24, 40), data["station"], 24, gris)
    p.restore()


def card_image(data, photo, frame, size=CARD_PX, **colors):
    img = QImage(size[0], size[1], QImage.Format_RGB32)
    img.setDotsPerMeterX(int(round(size[0] / CARD_MM[0] * 1000)))
    img.setDotsPerMeterY(int(round(size[1] / CARD_MM[1] * 1000)))
    p = QPainter(img)
    draw_card(p, size[0], size[1], data, photo, frame, **colors)
    p.end()
    return img


def save_pdf(path, data, photo, frame, **colors):
    """PDF d'une page de 14 x 9 cm. -> False si le fichier ne peut pas etre ecrit"""
    try:
        with open(path, "ab"):          # ouvert dans un lecteur de PDF, dossier protege...
            pass
    except OSError:
        return False
    pdf = QPdfWriter(path)
    pdf.setTitle("QSL %s" % data["call"])
    pdf.setResolution(300)
    pdf.setPageSize(QPageSize(QSizeF(*CARD_MM), QPageSize.Millimeter))
    pdf.setPageMargins(QMarginsF(0, 0, 0, 0))
    p = QPainter()
    if not p.begin(pdf):
        return False
    draw_card(p, pdf.width(), pdf.height(), data, photo, frame, **colors)
    return bool(p.end())


# ---------------------------------------------------------------- fenetre
class CardPreview(QLabel):
    """Apercu de la carte : glisser = cadrer la photo, molette = zoom."""

    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.last = None
        self.setFixedSize(700, 450)
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            self.last = QPointF(ev.position())
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev):
        if self.last is not None:
            pos = QPointF(ev.position())
            self.dlg.move_photo((pos.x() - self.last.x()) * W / self.width(),
                                (pos.y() - self.last.y()) * H / self.height())
            self.last = pos

    def mouseReleaseEvent(self, ev):
        self.last = None
        self.setCursor(Qt.OpenHandCursor)

    def wheelEvent(self, ev):
        self.dlg.zoom_photo(1.1 if ev.angleDelta().y() > 0 else 1 / 1.1)
        ev.accept()


class QslDialog(QDialog):
    """Fenetre « Ma carte QSL » (reste ouverte a cote de la fenetre principale)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.c = win.cfg.setdefault("qsl", {})
        self.shot = None                # photo prise (None = camera en direct)
        self.count = 0
        self.imported = None
        self.setWindowTitle(tr("Ma carte QSL"))
        root = QHBoxLayout(self)

        left = QVBoxLayout()
        root.addLayout(left)
        self.preview = CardPreview(self)
        left.addWidget(self.preview)
        row = QHBoxLayout()
        self.src_cam = QRadioButton(tr("Image de la caméra"))
        self.src_file = QRadioButton(tr("Image importée"))
        self.whole = QCheckBox(tr("Image entière"))
        self.whole.setToolTip(tr("Montre toute l'image, sans rien couper en haut ni en bas"))
        for b in (self.src_cam, self.src_file, self.whole):
            row.addWidget(b)
        row.addStretch(1)
        left.addLayout(row)
        self.photo_btn = QPushButton()
        self.photo_btn.setMinimumHeight(34)
        left.addWidget(self.photo_btn)
        tip = QLabel(tr("Glissez la photo pour la cadrer, molette pour zoomer."))
        tip.setProperty("role", "hint")
        left.addWidget(tip)
        left.addStretch(1)

        right = QVBoxLayout()
        root.addLayout(right)
        f = QFormLayout()
        right.addLayout(f)
        self.his = QLineEdit()
        self.his.setPlaceholderText(tr("Indicatif du correspondant"))
        self.rst = QLineEdit()
        self.rig = QComboBox()
        self.date, self.utc, self.mhz = QLineEdit(), QLineEdit(), QLineEdit()
        self.mode = QComboBox()
        self.mode.setEditable(True)
        self.mode.addItems(["CW", "LSB", "USB", "SSB", "FM", "AM", "RTTY", "FT8", "FT4", "SSTV", "DRM", "DATA3"])
        self.gear = QLineEdit()
        self.name = QLineEdit(self.c.get("name") or (win.cfg.get("weather") or {}).get("place", ""))
        self.name.setPlaceholderText(tr("Prénom, ville, pays"))
        self.message = QLineEdit(self.c.get("message") or tr("Merci et 73 !"))
        self.reread = QPushButton(tr("Relire l'heure et le poste"))
        self.reread.setToolTip(tr("Reprend la date, l'heure UTC, la fréquence et le mode de maintenant"))
        for label, w in ((tr("Indicatif"), self.his), ("RST", self.rst), (tr("Poste"), self.rig),
                         (tr("Date"), self.date), (tr("Heure UTC"), self.utc), (tr("Fréquence (MHz)"), self.mhz),
                         (tr("Mode"), self.mode), ("", self.reread), (tr("Matériel"), self.gear),
                         (tr("Nom et ville"), self.name), (tr("Message"), self.message)):
            f.addRow(label, w)
        self.name.setMinimumWidth(250)
        g = QGroupBox(tr("Couleurs de la carte"))        # 0.21.0
        grid = QGridLayout(g)
        self.color_btns = {}
        for n, (key, label) in enumerate((("bg", tr("Fond")), ("call", tr("Indicatifs")),
                                          ("accent", tr("Locator et trait")), ("text", tr("Textes")))):
            b = QPushButton(label)
            b.setToolTip(tr("Choisir une couleur"))
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, k=key: self.pick_color(k))
            grid.addWidget(b, n // 2, n % 2)
            self.color_btns[key] = b
        self.reset_btn = QPushButton(tr("Couleurs d'origine"))
        self.reset_btn.setAutoDefault(False)
        self.reset_btn.clicked.connect(self.reset_colors)
        grid.addWidget(self.reset_btn, 2, 0, 1, 2)
        right.addWidget(g)
        right.addStretch(1)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        right.addWidget(self.info)
        self.img_btn = QPushButton(tr("Enregistrer l'image"))
        self.img_btn.setMinimumHeight(38)
        self.pdf_btn = QPushButton(tr("PDF à imprimer (14 x 9 cm)"))
        for b in (self.img_btn, self.pdf_btn):
            b.setAutoDefault(False)
            right.addWidget(b)
        self.photo_btn.setAutoDefault(False)
        self.reread.setAutoDefault(False)

        self.fill_rigs()
        self.read_rig()
        self.load_import(self.c.get("path"))
        use_file = self.c.get("source") == "file" and self.imported is not None
        (self.src_file if use_file else self.src_cam).setChecked(True)
        self.whole.setChecked(bool(self.frame().get("whole")))

        self.src_cam.toggled.connect(self.source_changed)
        self.whole.toggled.connect(self.whole_changed)
        self.photo_btn.clicked.connect(self.photo_clicked)
        self.rig.currentIndexChanged.connect(lambda _: self.read_rig())
        self.reread.clicked.connect(lambda: self.read_rig())
        for w in (self.his, self.rst, self.date, self.utc, self.mhz, self.gear, self.name, self.message):
            w.textChanged.connect(lambda _: self.refresh())
        self.mode.editTextChanged.connect(lambda _: self.refresh())
        self.his.textEdited.connect(self._upper)
        self.img_btn.clicked.connect(self.save_image)
        self.pdf_btn.clicked.connect(self.save_pdf)

        self.live = QTimer(self)                # camera en direct dans l'apercu
        self.live.timeout.connect(self._live)
        self.live.start(150)
        self.counter = QTimer(self)
        self.counter.setInterval(1000)
        self.counter.timeout.connect(self._tick)
        self.name.setCursorPosition(0)
        self.show_colors()
        self.update_photo_button()
        self.refresh()
        self.his.setFocus()

    # ---- contact
    def fill_rigs(self):
        state = self.win.station.rig_state()
        self.rig.clear()
        self.rig.addItems([r["label"] for r in state["rigs"]])
        if state["active"] is not None:
            self.rig.setCurrentIndex(state["active"])
        self.rig.setEnabled(self.rig.count() > 0)

    def read_rig(self):
        """Date et heure de maintenant, frequence et mode du poste choisi."""
        now = time.gmtime()
        self.date.setText(time.strftime("%d/%m/%Y", now))
        self.utc.setText(time.strftime("%H:%M", now))
        rigs = self.win.station.rig_state()["rigs"]
        i = self.rig.currentIndex()
        if not 0 <= i < len(rigs):
            return
        r = rigs[i]
        self.gear.setText(rig_line(r))
        self.gear.setCursorPosition(0)          # le debut toujours visible
        self.mhz.setText(fmt_mhz(r["freq"]) if r["connected"] else "")
        self.mode.setEditText(qso_mode(r["mode"]) if r["connected"] else "")

    def _upper(self, text):
        pos = self.his.cursorPosition()
        self.his.setText(text.upper())
        self.his.setCursorPosition(pos)

    def data(self):
        cfg = self.win.cfg
        return {"call": cfg.get("callsign", ""), "locator": cfg.get("locator", ""),
                "name": self.name.text().strip(), "his": self.his.text().strip(), "date": self.date.text().strip(),
                "utc": self.utc.text().strip(), "mhz": self.mhz.text().strip(),
                "mode": self.mode.currentText().strip(), "rst": self.rst.text().strip(),
                "station": self.gear.text().strip(), "message": self.message.text().strip(),
                "no_photo": tr("Aucune image : caméra désactivée ?")}

    def colors(self):
        ap = self.win.cfg.get("appearance", {})
        out = {"call_color": band_color(ap, "call_color"), "loc_color": band_color(ap, "loc_color")}
        for key, val in (self.c.get("colors") or {}).items():
            if key in self.color_btns and val and QColor(val).isValid():
                out[key] = QColor(val)
        return out

    def shown_color(self, key):
        """Couleur visible sur la carte : celle choisie, sinon celle d'origine."""
        c = self.colors()
        return QColor(c.get(key) or {"bg": FOND, "call": c["call_color"] or JAUNE,
                                     "accent": c["loc_color"] or VERT, "text": BLANC}[key])

    def show_colors(self):
        for key, b in self.color_btns.items():
            col = self.shown_color(key).name()
            b.setStyleSheet("QPushButton { background:%s; color:%s; border:1px solid #888; border-radius:4px;"
                            " padding:4px 8px; }" % (col, best_text(col)))
        self.reset_btn.setEnabled(bool(self.c.get("colors")))

    def pick_color(self, key):
        col = QColorDialog.getColor(self.shown_color(key), self, tr("Choisir une couleur"))
        if col.isValid():
            self.c.setdefault("colors", {})[key] = col.name()
            self.show_colors()
            self.refresh()

    def reset_colors(self):
        self.c["colors"] = {}
        self.show_colors()
        self.refresh()

    # ---- photo
    def from_file(self):
        return self.src_file.isChecked()

    def frame(self):
        """Cadrage de la photo : un pour la camera, un pour l'image importee."""
        return self.c.setdefault("frame_file" if self.from_file() else "frame_cam", {})

    def camera_image(self):
        """Image de la camera seule (la premiere affichee), sans meteo, heure ni bandeau."""
        for fr in self.win.station.camera_frames():
            if fr is not None:
                h, w = fr.shape[:2]
                rgb = fr[:, :, ::-1].tobytes()
                return QImage(rgb, w, h, w * 3, QImage.Format_RGB888).copy()
        return None

    def photo(self):
        if self.from_file():
            return self.imported
        return self.shot if self.shot is not None else self.camera_image()

    def load_import(self, path):
        img = QImage(path) if path and os.path.isfile(path) else None
        if img is None or img.isNull():
            return False
        self.imported = img
        self.c["path"] = path
        return True

    def choose_file(self):
        pats = " ".join("*" + e for e in IMG_EXT)
        path, _ = QFileDialog.getOpenFileName(self, tr("Choisir l'image de la carte"), self.c.get("path", ""),
                                              tr("Images") + " (%s)" % pats)
        if not path:
            return False
        if not self.load_import(path):
            QMessageBox.warning(self, APP_NAME, tr("Cette image ne peut pas être lue :\n%s") % path)
            return False
        whole = bool((self.c.get("frame_file") or {}).get("whole"))
        self.c["frame_file"] = {"whole": whole}         # nouvelle image : cadrage de depart
        self.refresh()
        return True

    def source_changed(self, _=None):
        self.stop_count()
        if self.from_file() and self.imported is None and not self.choose_file():
            self.src_cam.setChecked(True)               # annule : on reste sur la camera
            return
        self.whole.blockSignals(True)
        self.whole.setChecked(bool(self.frame().get("whole")))
        self.whole.blockSignals(False)
        self.update_photo_button()
        self.refresh()

    def whole_changed(self, on):
        self.frame()["whole"] = on
        self.refresh()

    def update_photo_button(self):
        if self.from_file():
            t = tr("Choisir une autre image...")
        elif self.count:
            t = tr("Photo dans %d...") % self.count
        elif self.shot is not None:
            t = tr("Reprendre la photo")
        else:
            t = tr("Prendre la photo (dans 3 secondes)")
        self.photo_btn.setText(t)

    def photo_clicked(self):
        if self.from_file():
            self.choose_file()
        elif self.count:
            self.stop_count()
        elif self.shot is not None:
            self.shot = None                            # retour a la camera en direct
        else:
            self.count = 3
            self.counter.start()
        self.update_photo_button()
        self.refresh()

    def stop_count(self):
        self.count = 0
        self.counter.stop()

    def _tick(self):
        self.count -= 1
        if self.count <= 0:
            self.stop_count()
            self.shot = self.camera_image()
            self.refresh()
        self.update_photo_button()

    def move_photo(self, dx, dy):
        img, fr = self.photo(), self.frame()
        if img is None or fr.get("whole"):
            return
        src, dst = photo_rects(img.width(), img.height(), fr)
        k = src.width() / dst.width()
        for key, d, total, part, start in (("x", dx, img.width(), src.width(), 0.5),
                                           ("y", dy, img.height(), src.height(), 0.3)):
            free = total - part
            if free > 0.5:
                fr[key] = max(0.0, min(1.0, fr.get(key, start) - d * k / free))
        self.refresh()

    def zoom_photo(self, factor):
        fr = self.frame()
        if not fr.get("whole"):
            fr["zoom"] = max(1.0, min(ZOOM_MAX, fr.get("zoom", 1.0) * factor))
            self.refresh()

    # ---- apercu
    def _live(self):
        if self.isVisible() and not self.from_file() and self.shot is None:
            self.refresh()

    def refresh(self):
        r = self.devicePixelRatioF()
        size = (int(self.preview.width() * r), int(self.preview.height() * r))
        pix = QPixmap.fromImage(card_image(self.data(), self.photo(), self.frame(), size, **self.colors()))
        pix.setDevicePixelRatio(r)
        self.preview.setPixmap(pix)

    # ---- fichiers
    def _ask_path(self, title, ext, filters):
        folder = self.c.get("folder") or ""
        if not os.path.isdir(folder):
            folder = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation) or os.path.expanduser("~")
        d = self.data()
        ymd = "".join(reversed(d["date"].split("/")))
        name = file_name(d["call"], d["his"], ymd, d["utc"].replace(":", ""))
        path, _ = QFileDialog.getSaveFileName(self, title, os.path.join(folder, name + ext), filters)
        if path and not os.path.splitext(path)[1]:
            path += ext
        if path:
            self.c["folder"] = os.path.dirname(path)
        return path

    def _saved(self, ok, path):
        self.remember()
        if ok:
            self.info.setText(tr("Carte enregistrée : %s") % path)
            self.win.journal.write(tr("Carte QSL enregistrée : %s") % path)
        else:
            QMessageBox.warning(self, APP_NAME, tr("Impossible d'enregistrer la carte :\n%s") % path)

    def save_image(self):
        img = card_image(self.data(), self.photo(), self.frame(), **self.colors())   # avant la question
        path = self._ask_path(tr("Enregistrer l'image"), ".jpg", "JPEG (*.jpg *.jpeg);;PNG (*.png)")
        if path:
            png = path.lower().endswith(".png")
            self._saved(img.save(path, "PNG" if png else "JPEG", -1 if png else 95), path)

    def save_pdf(self):
        args = (self.data(), self.photo(), dict(self.frame()))
        path = self._ask_path(tr("PDF à imprimer (14 x 9 cm)"), ".pdf", "PDF (*.pdf)")
        if path:
            self._saved(save_pdf(path, *args, **self.colors()), path)

    def remember(self):
        self.c.update({"name": self.name.text().strip(), "message": self.message.text().strip(),
                       "source": "file" if self.from_file() else "cam"})
        save_config(self.win.cfg)

    def done(self, result):
        self.live.stop()
        self.stop_count()
        self.remember()
        super().done(result)
