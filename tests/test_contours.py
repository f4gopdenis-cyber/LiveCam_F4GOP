"""0.11.0 : contours decoratifs (chaque style, zone au-dessus du bandeau, rapidite, reglages, fenetres)."""
import copy
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def main():
    try:
        import numpy as np
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai sauté" % e)
        print("CONTOURS OK")
        sys.stdout.flush()
        return
    app = QApplication.instance() or QApplication([])
    from stationlive import cadres, config

    fc = copy.deepcopy(config.DEFAULT_CONFIG["frame"])
    assert not fc["enabled"] and fc["style"] in cadres.KINDS
    W, H, band = 1920, 1080, 110
    fr = cadres.Frame()
    assert fr.patches(fc, W, H, 0, H - band, 1.0) == []            # desactive : rien
    fc["enabled"] = True
    for k in cadres.KINDS:
        c = dict(fc, style=k, color="#FF0000")
        ps = fr.patches(c, W, H, 0, H - band, 1.0, "F4GOP")
        assert len(ps) == 4, k
        frame = np.full((H, W, 3), 128, np.uint8)
        for p in ps:
            p.blend(frame)
        assert (frame[H - band:] == 128).all(), k                     # jamais sur le bandeau des postes
        m = max(p.src.shape[0] for p in ps[:2])
        assert (frame[m + 2:H - band - m - 2, m + 2:W - m - 2] == 128).all(), k   # centre intact
        changed = (frame != 128).any(axis=2).sum()
        assert changed > 4000, (k, changed)                          # bien dessine
        if k not in ("dore", "arrondi", "noel"):
            red = (frame[:, :, 2] > 200) & (frame[:, :, 1] < 110)
            assert red.sum() > 1500, (k, red.sum())                  # dans sa couleur
    print("1. %d styles dessinés, dans leur couleur, centre et bandeau intacts" % len(cadres.KINDS))

    p1 = fr.patches(dict(fc, style="morse"), W, H, 0, H - band, 1.0, "F4GOP")[0].src
    p2 = fr.patches(dict(fc, style="morse"), W, H, 0, H - band, 1.0, "F5ABC")[0].src
    assert not np.array_equal(p1, p2)                                # le Morse suit l'indicatif
    assert cadres.morse_units("E")[0] == (True, 1) and cadres.morse_units("T")[0] == (True, 3)
    ps = fr.patches(dict(fc, style="filet"), W, H, 60, H - band - 50, 1.0)
    assert ps[0].y == 60 and ps[1].y + ps[1].src.shape[0] == H - band - 50   # autour des bandeaux défilants
    thin = fr.patches(dict(fc, size=50), W, H, 0, H - band, 1.0)[0].src.shape[0]
    thick = fr.patches(dict(fc, size=250), W, H, 0, H - band, 1.0)[0].src.shape[0]
    assert thick > thin
    a = fr.patches(dict(fc, style="noel"), W, H, 0, H - band, 1.0, now=0.0)
    b = fr.patches(dict(fc, style="noel"), W, H, 0, H - band, 1.0, now=0.5)
    assert len(a) == 4 and not np.array_equal(a[0].src, b[0].src)    # la guirlande clignote
    print("2. Guirlande qui clignote, Morse de l'indicatif, place laissée aux bandeaux, épaisseur réglable")

    ps = fr.patches(dict(fc, style="neon"), W, H, 0, H - band, 1.0)
    f = np.zeros((H, W, 3), np.uint8)
    t1 = time.perf_counter()
    for k in range(60):
        for p in ps:
            p.blend(f)
    ms = (time.perf_counter() - t1) / 60 * 1000
    assert ms < 15, ms
    print("3. %.1f ms par image (1080p)" % ms)

    cfg = config.load_config()
    assert "style" in cfg["frame"]
    pm = cadres.preview(dict(fc, style="dore"))
    assert not pm.isNull()
    from stationlive import ui
    cfg = copy.deepcopy(config.DEFAULT_CONFIG)

    class St:
        encoders = []
    d = ui.SettingsDialog(cfg, St())
    d.fr_enabled.setChecked(True)
    d.fr_style.setCurrentIndex(d.fr_style.findData("morse"))
    d.fr_size.setValue(150)
    d.accept()
    assert cfg["frame"]["style"] == "morse" and cfg["frame"]["enabled"] and cfg["frame"]["size"] == 150
    print("4. réglages enregistrés : %s" % cfg["frame"])
    print("CONTOURS OK")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
