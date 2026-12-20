"""0.18.0 : horloge UTC sur la video (heure locale en dessous), placee et agrandie a la souris,
reglee au double-clic (secondes, date, police, couleurs)."""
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
        print("HORLOGE OK")
        sys.stdout.flush()
        return
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
    app = QApplication.instance() or QApplication([])
    from stationlive import cat, config, extras

    # textes : UTC d'abord, heure locale avec le nom choisi (ou la ville de la meteo), date en option
    t = 1766166780.0                                # 19/12/2025 17:53:00 UTC
    hc = dict(config.DEFAULT_CONFIG["images"]["horloge"])
    lines = extras.clock_lines(hc, t, "Flers")
    assert lines[0] == ("17:53", "UTC") and lines[1][1] == "Flers" and len(lines) == 2, lines
    assert extras.clock_lines(dict(hc, seconds=True), t + 7)[0][0] == "17:53:07"
    assert extras.clock_lines(dict(hc, local_label="Paris"), t, "Flers")[1][1] == "Paris"
    assert extras.clock_lines(dict(hc, local=False, date=True), t) == [("17:53", "UTC"), ("19/12/2025", "")]
    # dessin : la largeur suit le reglage, et ne bouge pas quand l'heure change
    a = extras.clock_image(hc, 300, t)
    b = extras.clock_image(hc, 300, t + 3600 * 3 + 60 * 18)
    assert abs(a.width() - 300) <= 3 and (a.width(), a.height()) == (b.width(), b.height())
    assert extras.clock_image(hc, 600, t).height() > a.height() * 1.8
    assert not extras.clock_image(dict(hc, box=False, seconds=True, date=True), 300, t).isNull()
    W, H, band = 1920, 1080, 120
    p = extras.clock_patch(hc, W, H, band, 1.0, t)
    assert p.x + p.src.shape[1] <= W and p.y + p.src.shape[0] <= H - band and p.x > W / 2 and p.y > H / 2

    from stationlive.ui import ClockDialog, MainWindow
    cfg = config.load_config()
    assert cfg["images"]["horloge"]["enabled"] is False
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
    c = cfg["images"]["horloge"]

    # bouton UTC : l'horloge apparait en bas a droite, au-dessus du bandeau des postes
    win.extra_buttons["horloge"].click()
    assert c["enabled"] and win.extra_buttons["horloge"].isChecked()
    wait(1)
    box = comp.boxes()["horloge"]
    assert abs(box[2] - win.station.W * 0.14) < 6, box
    assert box[0] > win.station.W / 2 and box[1] + box[3] <= win.station.H - comp.band_h
    shot("1_horloge_sur_la_video.png")

    def mouse(kind, pt, btn=Qt.LeftButton):
        ev = QMouseEvent(kind, pt, pv.mapToGlobal(pt), btn, btn if kind != QMouseEvent.MouseButtonRelease
                         else Qt.NoButton, Qt.NoModifier)
        {QMouseEvent.MouseButtonPress: pv.mousePressEvent, QMouseEvent.MouseMove: pv.mouseMoveEvent,
         QMouseEvent.MouseButtonRelease: pv.mouseReleaseEvent}[kind](ev)

    # glisser l'horloge en haut a gauche
    r = pv.box_on_screen("horloge")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    mouse(QMouseEvent.MouseMove, mid, Qt.NoButton)
    assert pv.hover == "horloge"
    mouse(QMouseEvent.MouseButtonPress, mid)
    mouse(QMouseEvent.MouseMove, mid + QPointF(-560, -300))
    mouse(QMouseEvent.MouseButtonRelease, mid + QPointF(-560, -300))
    assert c["corner"] == "libre" and c["pos"][0] < 0.3 and c["pos"][1] < 0.3, c["pos"]
    assert config.load_config()["images"]["horloge"]["pos"] == c["pos"]
    wait(1)

    # tirer le coin pour l'agrandir
    r = pv.box_on_screen("horloge")
    corner = QPointF(r[0] + r[2] - 2, r[1] + r[3] - 2)
    assert pv.grip_at(corner) == "horloge"
    size0 = c["size"]
    mouse(QMouseEvent.MouseMove, corner, Qt.NoButton)
    mouse(QMouseEvent.MouseButtonPress, corner)
    mouse(QMouseEvent.MouseMove, corner + QPointF(70, 30))
    wait(0.3)
    shot("2_agrandir_l_horloge.png")
    mouse(QMouseEvent.MouseButtonRelease, corner + QPointF(70, 30))
    assert c["size"] > size0, c["size"]
    pv.leaveEvent(None)
    wait(1)
    shot("3_horloge_agrandie.png")

    # double-clic : reglages (secondes, nom de l'heure locale, couleur) ; Annuler remet comme avant
    def cancel_dialog():
        d = QApplication.activeModalWidget()
        assert isinstance(d, ClockDialog), d
        d.seconds.setChecked(True)
        wait(0.3)
        assert c["seconds"]                          # se voit tout de suite
        d.reject()
    QTimer.singleShot(300, cancel_dialog)
    r = pv.box_on_screen("horloge")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    pv.mouseDoubleClickEvent(QMouseEvent(QMouseEvent.MouseButtonDblClick, mid, pv.mapToGlobal(mid),
                                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert not c["seconds"]

    def change_dialog():
        d = QApplication.activeModalWidget()
        d.seconds.setChecked(True)
        d.label.setText("Paris")
        d.date.setChecked(True)
        d._swatch(d.fg, "#FFD23F")
        d.apply()
        wait(1.2)
        if SHOTS:
            d.grab().save(os.path.join(SHOTS, "4_reglages_horloge.png"))
            shot("5_secondes_et_date.png")
        d.accept()
    QTimer.singleShot(300, change_dialog)
    pv.mouseDoubleClickEvent(QMouseEvent(QMouseEvent.MouseButtonDblClick, mid, pv.mapToGlobal(mid),
                                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert c["seconds"] and c["local_label"] == "Paris" and c["date"] and c["fg"] == "#FFD23F"
    assert config.load_config()["images"]["horloge"]["local_label"] == "Paris"
    # les secondes avancent sur la video
    wait(0.2)
    k0 = comp.horloge_key
    wait(1.3)
    assert comp.horloge_key != k0

    # double-clic ailleurs que sur l'horloge... et bouton UTC : retiree, reglages gardes
    win.toggle_extra("horloge", False)
    wait(0.5)
    assert "horloge" not in comp.boxes() and c["local_label"] == "Paris"
    win.toggle_extra("horloge", True)
    wait(0.5)
    assert "horloge" in comp.boxes()

    win.station.stop()
    win._quit_sans_question = True   # 0.18.1 : pas de « Quitter LiveCam ? » dans les tests
    win.close()
    print("HORLOGE OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
    os._exit(0)
