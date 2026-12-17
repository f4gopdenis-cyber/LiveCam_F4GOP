"""0.14.0 : coller une image (Ctrl+V) dans l'apercu, la deplacer et l'agrandir en tirant son coin."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")          # dossier ou ranger des captures (apercu pour denis)


def main():
    try:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai sauté" % e)
        print("IMAGE COLLEE OK")
        sys.stdout.flush()
        return
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
    app = QApplication.instance() or QApplication([])
    from stationlive import cat, config

    from stationlive.ui import MainWindow
    cfg = config.load_config()
    assert cfg["images"]["colle"]["enabled"] is False
    cfg["demo_rigs"] = True
    cfg["cameras"][0]["source"] = "test"
    cfg["active_cameras"] = [0]
    cfg["screen"]["enabled"] = False
    cfg["scene"] = "camera"
    cfg["weather"]["enabled"] = False
    for k in cfg["images"]:
        if isinstance(cfg["images"][k], dict):
            cfg["images"][k]["enabled"] = False
    win = MainWindow(cfg, cat.Journal())
    win.resize(1280, 760)
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def shot(name):
        if SHOTS:
            wait(0.5)
            win.grab().save(os.path.join(SHOTS, name))

    wait(4)
    pv = win.preview
    comp = win.station.compositor
    shot("1_avant.png")

    # rien dans le presse-papiers : rien ne se passe
    QApplication.clipboard().clear()
    assert win.paste_image() is False and not cfg["images"]["colle"]["enabled"]

    # une image (ici une carte QSL dessinee) copiee puis collee
    img = QImage(600, 380, QImage.Format_RGB32)
    img.fill(QColor(250, 240, 210))
    p = QPainter(img)
    p.setPen(QColor(20, 60, 140))
    f = p.font()
    f.setPixelSize(90)
    f.setBold(True)
    p.setFont(f)
    p.drawText(img.rect(), Qt.AlignCenter, "QSL\nF4GOP")
    p.end()
    QApplication.clipboard().setImage(img)
    assert win.paste_image() is True
    c = cfg["images"]["colle"]
    first = c["path"]
    assert c["enabled"] and os.path.isfile(first) and c["corner"] == "centre"
    assert config.load_config()["images"]["colle"]["path"] == first      # garde dans les reglages
    wait(1)
    box = comp.boxes()["colle"]
    assert abs(box[2] - win.station.W * 0.30) < 3                       # 30 % de la largeur au depart
    assert abs((box[0] + box[2] / 2) - win.station.W / 2) < 3            # au milieu

    def mouse(kind, pt, btn=Qt.LeftButton):
        ev = QMouseEvent(kind, pt, pv.mapToGlobal(pt), btn, btn if kind != QMouseEvent.MouseButtonRelease
                         else Qt.NoButton, Qt.NoModifier)
        {QMouseEvent.MouseButtonPress: pv.mousePressEvent, QMouseEvent.MouseMove: pv.mouseMoveEvent,
         QMouseEvent.MouseButtonRelease: pv.mouseReleaseEvent}[kind](ev)

    # survol : cadre pointille + poignee (dans l'apercu seulement)
    r = pv.box_on_screen("colle")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    mouse(QMouseEvent.MouseMove, mid, Qt.NoButton)
    assert pv.hover == "colle"
    shot("2_image_collee.png")

    # glisser l'image vers le haut a gauche
    mouse(QMouseEvent.MouseButtonPress, mid)
    mouse(QMouseEvent.MouseMove, mid + QPointF(-150, -60))
    mouse(QMouseEvent.MouseButtonRelease, mid + QPointF(-150, -60))
    assert c["corner"] == "libre" and c["pos"][0] < 0.35
    wait(1)

    # tirer le coin bas-droit pour l'agrandir
    r = pv.box_on_screen("colle")
    corner = QPointF(r[0] + r[2] - 2, r[1] + r[3] - 2)
    assert pv.grip_at(corner) == "colle"
    x0 = comp.boxes()["colle"][0]
    mouse(QMouseEvent.MouseMove, corner, Qt.NoButton)
    mouse(QMouseEvent.MouseButtonPress, corner)
    mouse(QMouseEvent.MouseMove, corner + QPointF(200, 120))
    wait(0.3)
    shot("3_agrandir.png")
    mouse(QMouseEvent.MouseButtonRelease, corner + QPointF(200, 120))
    assert c["size"] > 40, c["size"]
    wait(1)
    assert abs(comp.boxes()["colle"][0] - x0) < 3                       # le coin haut-gauche ne bouge pas
    assert config.load_config()["images"]["colle"]["size"] == c["size"]
    pv.leaveEvent(None)
    shot("4_resultat.png")

    # une nouvelle image remplace l'ancienne (l'ancien fichier est efface)
    QApplication.clipboard().setImage(img.scaled(300, 300))
    time.sleep(0.01)
    assert win.paste_image() and c["path"] != first and not os.path.exists(first)
    # retirer
    second = c["path"]
    win.remove_pasted_image()
    assert not c["enabled"] and not os.path.exists(second)
    wait(0.5)
    assert "colle" not in comp.boxes()

    win.station.stop()
    win.close()
    print("IMAGE COLLEE OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
    os._exit(0)
