"""0.16.0 : bulle de texte sur la video, placee et agrandie a la souris, texte change au double-clic."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")          # dossier ou ranger des captures (apercu pour denis)


def main():
    try:
        from PySide6.QtCore import QPointF, Qt, QTimer
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai sauté" % e)
        print("BULLE OK")
        sys.stdout.flush()
        return
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
    app = QApplication.instance() or QApplication([])
    from stationlive import cat, config, extras

    # dessin seul : la police suit la largeur, le texte va a la ligne, chaque forme se dessine
    small = extras.bubble_image("Bonjour", 300, 900)
    big = extras.bubble_image("Bonjour", 600, 900)
    assert abs(big.width() - 2 * small.width()) < 12 and big.height() > small.height()
    long_txt = extras.bubble_image("Bonjour à tous, QRV sur 40 m ce soir en FT8 et en SSB", 400, 900)
    assert long_txt.height() > small.height() * 1.5                      # plusieurs lignes
    tiny = extras.bubble_image("x " * 400, 400, 200)
    assert tiny.height() <= 215                                          # texte trop long : police reduite
    for style, _ in extras.BUBBLE_STYLES:
        for tail, _ in extras.BUBBLE_TAILS:
            assert not extras.bubble_image("73", 300, 500, 1.0, style, tail).isNull()

    from stationlive.ui import BubbleDialog, MainWindow
    cfg = config.load_config()
    assert cfg["images"]["bulle"]["enabled"] is False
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

    def shot(name, widget=None):
        if SHOTS:
            wait(0.5)
            (widget or win).grab().save(os.path.join(SHOTS, name))

    wait(4)
    pv = win.preview
    comp = win.station.compositor
    c = cfg["images"]["bulle"]

    # bouton Bulle sans texte : la fenetre s'ouvre ; Annuler -> pas de bulle
    def cancel_dialog():
        d = QApplication.activeModalWidget()
        assert isinstance(d, BubbleDialog), d
        d.text.setPlainText("essai")
        wait(0.3)
        assert c["enabled"]                         # se voit pendant la saisie
        d.reject()
    QTimer.singleShot(300, cancel_dialog)
    win.toggle_extra("bulle", True)
    assert not c["enabled"] and not c["text"] and not win.extra_buttons["bulle"].isChecked()

    # on ecrit le texte puis OK
    def fill_dialog():
        d = QApplication.activeModalWidget()
        d.text.setPlainText("Bonjour à tous !\nQRV sur 40 m ce soir")
        wait(1)
        shot("1_fenetre_bulle.png")
        if SHOTS:
            d.grab().save(os.path.join(SHOTS, "1b_reglages_bulle.png"))
        d.accept()
    QTimer.singleShot(300, fill_dialog)
    win.toggle_extra("bulle", True)
    assert c["enabled"] and c["text"].startswith("Bonjour") and win.extra_buttons["bulle"].isChecked()
    assert config.load_config()["images"]["bulle"]["text"] == c["text"]     # garde dans les reglages
    wait(1)
    box = comp.boxes()["bulle"]
    assert abs(box[2] - win.station.W * 0.30) < 12                      # 30 % de la largeur au depart

    def mouse(kind, pt, btn=Qt.LeftButton):
        ev = QMouseEvent(kind, pt, pv.mapToGlobal(pt), btn, btn if kind != QMouseEvent.MouseButtonRelease
                         else Qt.NoButton, Qt.NoModifier)
        {QMouseEvent.MouseButtonPress: pv.mousePressEvent, QMouseEvent.MouseMove: pv.mouseMoveEvent,
         QMouseEvent.MouseButtonRelease: pv.mouseReleaseEvent}[kind](ev)

    # glisser la bulle vers le haut a droite (pres de la tete de l'operateur)
    r = pv.box_on_screen("bulle")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    mouse(QMouseEvent.MouseMove, mid, Qt.NoButton)
    assert pv.hover == "bulle"
    mouse(QMouseEvent.MouseButtonPress, mid)
    mouse(QMouseEvent.MouseMove, mid + QPointF(150, -90))
    mouse(QMouseEvent.MouseButtonRelease, mid + QPointF(150, -90))
    assert c["corner"] == "libre" and c["pos"][0] > 0.4
    wait(1)

    # tirer le coin pour l'agrandir
    r = pv.box_on_screen("bulle")
    corner = QPointF(r[0] + r[2] - 2, r[1] + r[3] - 2)
    assert pv.grip_at(corner) == "bulle"
    size0 = c["size"]
    mouse(QMouseEvent.MouseMove, corner, Qt.NoButton)
    mouse(QMouseEvent.MouseButtonPress, corner)
    mouse(QMouseEvent.MouseMove, corner + QPointF(80, 40))
    wait(0.3)
    shot("2_agrandir_la_bulle.png")
    mouse(QMouseEvent.MouseButtonRelease, corner + QPointF(80, 40))
    assert c["size"] > size0, c["size"]
    pv.leaveEvent(None)
    wait(1)
    shot("3_resultat.png")

    # double-clic : on change le texte, la forme et les couleurs
    def change_dialog():
        d = QApplication.activeModalWidget()
        assert d.text.toPlainText().startswith("Bonjour")
        d.text.setPlainText("73 de F4GOP !")
        d.style.setCurrentIndex(d.style.findData("pensee"))
        d.tail.setCurrentIndex(d.tail.findData("bas-droite"))
        d._swatch(d.bg, "#FFE45C")
        d.apply()
        d.accept()
    QTimer.singleShot(300, change_dialog)
    r = pv.box_on_screen("bulle")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    pv.mouseDoubleClickEvent(QMouseEvent(QMouseEvent.MouseButtonDblClick, mid, pv.mapToGlobal(mid),
                                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert c["text"] == "73 de F4GOP !" and c["style"] == "pensee" and c["bg"] == "#FFE45C"
    wait(1)
    shot("4_pensee_jaune.png")

    # retirer (bouton ou clic droit) : plus de bulle, le texte reste pour la prochaine fois
    win.toggle_extra("bulle", False)
    wait(0.5)
    assert "bulle" not in comp.boxes() and c["text"] == "73 de F4GOP !"
    win.toggle_extra("bulle", True)                  # texte deja la : pas de fenetre
    assert c["enabled"]

    win.station.stop()
    win.close()
    print("BULLE OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
    os._exit(0)
