# -*- coding: utf-8 -*-
"""0.20.0 : « Ma carte QSL » : image de la camera ou importee, contact lu sur le poste, JPEG / PNG / PDF."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp()
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = TMP
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")

try:
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter
    from PySide6.QtWidgets import QApplication, QColorDialog, QFileDialog, QMessageBox
except ImportError:
    print("PySide6 absent : partie fenetre ignoree\nQSL OK")
    sys.exit(0)

from stationlive import cat, config


def main():
    app = QApplication(sys.argv)
    from stationlive import qsl
    from stationlive.ui import MainWindow

    # contact
    assert [qsl.qso_mode(m) for m in ("CW-R", "LSB", "USB", "FSK-R", "FM", "")] == \
        ["CW", "LSB", "USB", "RTTY", "FM", ""]
    assert qsl.fmt_mhz(7014031) == "7,014" and qsl.fmt_mhz(0) == ""
    assert qsl.file_name("F4GOP", "EA8/F1XYZ/P", "20261222", "0757") == "QSL_F4GOP_EA8-F1XYZ-P_20261222_0757"

    # cadrage : jamais en dehors de la photo, proportions gardees
    for iw, ih in ((640, 480), (1707, 921), (600, 1200), (3000, 500)):
        for fr in ({}, {"x": 0, "y": 0}, {"x": 1, "y": 1, "zoom": 3}, {"whole": True}):
            s, d = qsl.photo_rects(iw, ih, fr)
            assert s.left() >= -0.01 and s.top() >= -0.01 and s.right() <= iw + 0.01 and s.bottom() <= ih + 0.01
            assert abs(s.width() / s.height() - d.width() / d.height()) < 0.01
            assert d.width() <= qsl.W + 0.01 and d.height() <= qsl.PHOTO_H + 0.01

    cfg = config.load_config()
    cfg.update({"demo_rigs": True, "check_updates": False, "active_cameras": [0], "scene": "camera"})
    cfg["cameras"][0]["source"] = "test"
    cfg["screen"]["enabled"] = False
    cfg["weather"]["enabled"] = False
    if SHOTS:
        cfg["appearance"].update({"theme": os.environ.get("LIVECAM_THEME", ""), "call_color": "#FFFF00",
                                  "loc_color": "#3DDC91"})
        cfg["rigs"][1].update({"label": "TS-890S", "antenna": "Loop 82,50 m", "power": 100})
        cfg["qsl"]["name"] = "Denis, La Lande-Patry, France"
    win = MainWindow(cfg, cat.Journal())
    win.start_size()
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def shot(name, widget):
        if SHOTS:
            wait(0.3)
            widget.grab().save(os.path.join(SHOTS, name))

    wait(3)
    shot("fenetre_principale.png", win)
    win.qsl_btn.click()
    d = win.qsl_win
    assert d.isVisible() and d.src_cam.isChecked()
    d.rig.setCurrentIndex(1)
    d.his.setText("")
    d.his.insert("F1XYZ")
    d.rst.setText("599")
    state = win.station.rig_state()["rigs"][1]
    assert d.mhz.text() and d.mode.currentText() == qsl.qso_mode(state["mode"]), d.mode.currentText()
    assert d.date.text() == time.strftime("%d/%m/%Y", time.gmtime())

    # photo : 3 secondes, puis elle ne bouge plus
    assert all(d.mode.findText(m) >= 0 for m in ("LSB", "USB", "DRM", "DATA3"))
    assert d.photo() is not None and d.shot is None
    d.photo_btn.click()
    assert d.count == 3
    wait(3.4)
    assert d.shot is not None and d.count == 0
    a = d.photo()
    wait(0.5)
    assert d.photo() is a
    shot("fenetre_camera.png", d)

    # fichiers
    out = {}
    QFileDialog.getSaveFileName = staticmethod(lambda *k: (out["path"], ""))
    errors = []
    QMessageBox.warning = staticmethod(lambda *k: errors.append(k[-1]))
    for ext in (".jpg", ".png"):
        out["path"] = os.path.join(TMP, "carte" + ext)
        d.img_btn.click()
        img = QImage(out["path"])
        assert (img.width(), img.height()) == qsl.CARD_PX, ext
    out["path"] = os.path.join(TMP, "carte.pdf")
    d.pdf_btn.click()
    pdf = open(out["path"], "rb").read()
    assert pdf[:4] == b"%PDF" and pdf.count(b"/Type /Page\n") == 1
    assert not errors
    out["path"] = os.path.join(TMP, "absent", "carte.pdf")
    d.pdf_btn.click()
    assert len(errors) == 1

    # image importee : rouge a gauche, bleue a droite
    src = os.environ.get("LIVECAM_QSL_IMAGE")
    if not src:
        img = QImage(1700, 900, QImage.Format_RGB32)
        img.fill(QColor("#0000FF"))
        p = QPainter(img)
        p.fillRect(0, 0, 850, 900, QColor("#FF0000"))
        p.end()
        src = os.path.join(TMP, "station.png")
        img.save(src)
    QFileDialog.getOpenFileName = staticmethod(lambda *k: ("", ""))
    d.src_file.click()
    assert d.src_cam.isChecked()                    # annule : retour a la camera
    QFileDialog.getOpenFileName = staticmethod(lambda *k: (src, ""))
    d.src_file.click()
    assert d.from_file() and d.imported is not None
    shot("fenetre_importee.png", d)
    if SHOTS:
        qsl.card_image(d.data(), d.photo(), d.frame(), **d.colors()).save(os.path.join(SHOTS, "carte_importee.png"))
        qsl.save_pdf(os.path.join(SHOTS, "carte.pdf"), d.data(), d.photo(), d.frame(), **d.colors())
    if not os.environ.get("LIVECAM_QSL_IMAGE"):
        card = qsl.card_image(d.data(), d.photo(), d.frame())
        assert card.pixelColor(100, 300).red() > 200 and card.pixelColor(1500, 300).blue() > 200

    # molette puis glisser vers la droite : on voit la partie gauche
    d.zoom_photo(2)
    pv = d.preview

    def mouse(kind, x, y, fn):
        pt = QPointF(x, y)
        fn(QMouseEvent(kind, pt, pv.mapToGlobal(pt), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    mouse(QMouseEvent.MouseButtonPress, 100, 100, pv.mousePressEvent)
    mouse(QMouseEvent.MouseMove, 690, 100, pv.mouseMoveEvent)
    mouse(QMouseEvent.MouseButtonRelease, 690, 100, pv.mouseReleaseEvent)
    assert d.frame()["x"] < 0.1, d.frame()
    d.whole.click()
    assert d.frame()["whole"]
    shot("fenetre_image_entiere.png", d)

    # couleurs : choisies, visibles sur la carte, gardees, puis d'origine
    assert "bg" not in d.colors() and not d.reset_btn.isEnabled()
    for key, col in (("bg", "#7A1020"), ("call", "#FFFFFF"), ("accent", "#FFC040"), ("text", "#FFE8D0")):
        QColorDialog.getColor = staticmethod(lambda *k, c=col: QColor(c))
        d.color_btns[key].click()
    card = qsl.card_image(d.data(), d.photo(), d.frame(), **d.colors())
    assert card.pixelColor(1640, 1050).name() == "#7a1020" and card.pixelColor(800, 759).name() == "#ffc040"
    shot("fenetre_couleurs.png", d)
    QColorDialog.getColor = staticmethod(lambda *k: QColor())      # annule : rien ne change
    d.color_btns["bg"].click()
    assert d.c["colors"]["bg"] == "#7a1020"

    # fermee puis rouverte : meme image, meme cadrage, meme nom
    d.name.setText("Denis, Flers")
    d.close()
    c = config.load_config()["qsl"]
    assert c["source"] == "file" and c["path"] == src and c["frame_file"]["whole"] and c["name"] == "Denis, Flers"
    win.qsl_btn.click()
    d = win.qsl_win
    assert config.load_config()["qsl"]["colors"]["text"] == "#ffe8d0" and "bg" in d.colors()
    d.reset_btn.click()
    assert "bg" not in d.colors() and d.shown_color("bg") == qsl.FOND
    assert d.from_file() and d.whole.isChecked() and d.name.text() == "Denis, Flers" and d.his.text() == ""

    # sans camera : la carte le dit, sans erreur
    cfg["active_cameras"] = []
    d.src_cam.click()
    assert d.photo() is None
    wait(0.5)
    d.close()
    win._quit_sans_question = True
    win.close()
    print("QSL OK")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
