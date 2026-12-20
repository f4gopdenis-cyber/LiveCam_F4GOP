"""0.12.0 : zoom de la camera a la souris (molette = agrandir / reduire, glisser = se deplacer,
double-clic = 100 %), dans l'image du direct et dans l'apercu."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def main():
    try:
        import numpy as np
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent, QWheelEvent
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai sauté" % e)
        print("ZOOM OK")
        sys.stdout.flush()
        return
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
    app = QApplication.instance() or QApplication([])
    from stationlive import cat, config, core

    # --- calcul de l'image zoomee
    img = np.zeros((720, 1280, 3), np.uint8)
    img[:, 640:] = 255                                   # moitie droite blanche
    assert core.zoom_view(img, None) is img
    assert core.zoom_view(img, {"z": 1.0}) is img
    v = core.zoom_view(img, {"z": 2.0, "cx": 0.5, "cy": 0.5})
    assert v.shape == (360, 640, 3)                      # meme forme 16/9
    v = core.zoom_view(img, {"z": 2.0, "cx": 0.99, "cy": 0.5})
    assert v.shape == (360, 640, 3) and v.min() == 255   # centre garde dans l'image : tout a droite
    v = core.zoom_view(img, {"z": 0.5})
    assert v.shape == img.shape and tuple(v[0, 0]) == core.FOND and v[360, 900].min() == 255
    assert core.zoom_value({"z": 99}) == core.ZOOM_MAX and core.zoom_value({"z": "x"}) == 1.0
    assert core.zoom_center({"cx": 0, "cy": 1}, 4) == (0.125, 0.875)
    v = core.zoom_view(img, {"z": 0.5, "cx": 0.0, "cy": 1.0})         # 0.12.1 : reduite, placee en bas a gauche
    assert tuple(v[0, 0]) == core.FOND and v[719, 0].max() == 0 and v[719, 330].min() == 255
    assert core.zoom_center({"cx": 0, "cy": 1}, 0.5) == (0.25, 0.75)

    # --- fenetre : molette, glisser, double-clic sur l'apercu
    from stationlive.ui import MainWindow
    cfg = config.load_config()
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
    t0 = time.time()
    while time.time() - t0 < 4:
        app.processEvents()
        time.sleep(0.02)
    pv = win.preview
    comp = win.station.compositor
    assert comp.camera_at(960, 300)[0] == 0
    pt = QPointF(pv.width() / 2 + 100, pv.height() / 2 - 60)
    assert pv.camera_at(pt) and not pv.element_at(pt)

    def wheel(dy, mods=Qt.NoModifier):
        ev = QWheelEvent(pt, pv.mapToGlobal(pt), QPoint(0, 0), QPoint(0, dy), Qt.NoButton, mods,
                         Qt.NoScrollPhase, False)
        pv.wheelEvent(ev)

    def mouse(kind, p, btn=Qt.LeftButton):
        ev = QMouseEvent(kind, p, pv.mapToGlobal(p), btn, btn if kind != QMouseEvent.MouseButtonRelease
                         else Qt.NoButton, Qt.NoModifier)
        {QMouseEvent.MouseButtonPress: pv.mousePressEvent, QMouseEvent.MouseMove: pv.mouseMoveEvent,
         QMouseEvent.MouseButtonRelease: pv.mouseReleaseEvent,
         QMouseEvent.MouseButtonDblClick: pv.mouseDoubleClickEvent}[kind](ev)

    zc = lambda: cfg["cameras"][0].get("zoom") or {}
    for _ in range(8):
        wheel(120)
    z = zc()["z"]
    assert 2.0 < z < 2.3, z
    assert zc()["cx"] > 0.5 and zc()["cy"] < 0.5          # agrandi vers le point sous la souris
    saved = config.load_config()
    assert abs(saved["cameras"][0]["zoom"]["z"] - z) < 1e-6  # garde dans les reglages
    cx = zc()["cx"]
    mouse(QMouseEvent.MouseButtonPress, pt)
    mouse(QMouseEvent.MouseMove, pt + QPointF(80, 0))
    mouse(QMouseEvent.MouseButtonRelease, pt + QPointF(80, 0))
    assert zc()["cx"] < cx                                # glisser a droite = voir plus a gauche
    for _ in range(40):
        wheel(120)
    assert zc()["z"] == core.ZOOM_MAX
    for _ in range(60):
        wheel(-120)
    assert zc()["z"] == core.ZOOM_MIN
    c0 = (zc()["cx"], zc()["cy"])
    mouse(QMouseEvent.MouseButtonPress, pt)                # image reduite : on la place ou l'on veut
    mouse(QMouseEvent.MouseMove, pt + QPointF(-60, 40))
    mouse(QMouseEvent.MouseButtonRelease, pt + QPointF(-60, 40))
    assert zc()["cx"] < c0[0] and zc()["cy"] > c0[1]
    assert config.load_config()["cameras"][0]["zoom"]["cx"] == zc()["cx"]
    for _ in range(8):
        wheel(120)
    assert zc()["z"] == 1.0                              # on s'arrete a 100 % en passant
    wheel(120)
    mouse(QMouseEvent.MouseButtonDblClick, pt)
    assert zc() == {"z": 1.0, "cx": 0.5, "cy": 0.5}

    # l'image du direct suit le zoom
    cfg["cameras"][0]["zoom"] = {"z": 3.0, "cx": 0.5, "cy": 0.5}
    raw = win.station.cameras[0].read()
    shown = win.station.camera_frames()[0]
    assert shown.shape[1] == round(raw.shape[1] / 3)

    # 2 cameras en incrustation : molette = taille de la petite, Ctrl + molette = son zoom
    cfg["cameras"][1]["source"] = "test"
    cfg["active_cameras"] = [0, 1]
    cfg["dual_layout"] = "pip"
    win.station.cameras[1] = core.make_camera(cfg["cameras"][1], win.station.journal)
    t0 = time.time()
    while time.time() - t0 < 2:
        app.processEvents()
        time.sleep(0.02)
    box = comp.boxes()["pip"]
    k = pv._geom()[2]
    ox, oy = pv._geom()[:2]
    pt = QPointF(ox + (box[0] + box[2] / 2) * k, oy + (box[1] + box[3] / 2) * k)
    assert pv.element_at(pt) == "pip" and pv.camera_at(pt)[0] == 1
    size = cfg["pip"]["size"]
    wheel(120)
    assert cfg["pip"]["size"] == size + 2 and not (cfg["cameras"][1].get("zoom") or {}).get("z", 1) > 1
    wheel(120, Qt.ControlModifier)
    assert cfg["cameras"][1]["zoom"]["z"] > 1 and cfg["pip"]["size"] == size + 2

    win.station.stop()
    win._quit_sans_question = True   # 0.18.1 : pas de « Quitter LiveCam ? » dans les tests
    win.close()
    print("ZOOM OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
    os._exit(0)
