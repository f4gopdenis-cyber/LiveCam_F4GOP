"""0.9.0 : bandeau defilant (rendu, defilement, couleurs, reglages enregistres, fenetre principale)."""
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
        print("BANDEAU OK")
        sys.stdout.flush()
        return
    app = QApplication.instance() or QApplication([])
    from stationlive import config, extras

    tc = copy.deepcopy(config.DEFAULT_CONFIG["ticker"])
    assert not tc["enabled"] and len(tc["messages"]) == 5
    W, H, band = 1920, 1080, 110
    tk = extras.Ticker()
    assert tk.patch(dict(tc, enabled=True), W, H, band, 1.0) is None       # aucun message : rien
    tc["enabled"] = True
    tc["messages"][0].update(text="QRV 20 m FT8 ce soir", color="#FF0000")
    tc["messages"][1].update(text="caché", on=False)
    assert [t for t, _ in extras.ticker_messages(tc)] == ["QRV 20 m FT8 ce soir"]
    p = tk.patch(tc, W, H, band, 1.0, now=tk.t0)
    assert p.src.shape[1] == W and p.y == H - band - tk.h, (p.src.shape, p.y)
    frame = np.zeros((H, W, 3), np.uint8)
    p.blend(frame)
    zone = frame[p.y:p.y + tk.h]
    red = (zone[:, :, 2] > 180) & (zone[:, :, 1] < 80)
    assert red.sum() > 500, red.sum()                       # le texte rouge est bien dessiné
    assert frame[:p.y].max() == 0                           # rien au-dessus du bandeau
    print("1. bandeau en bas, texte dans sa couleur, message décoché absent")

    a = tk.patch(tc, W, H, band, 1.0, now=tk.t0 + 1.0)
    b = tk.patch(tc, W, H, band, 1.0, now=tk.t0 + 1.0 + 1 / 30)
    assert a.src.shape == b.src.shape and not np.array_equal(a.src, b.src)
    for k in range(200):                                    # bord du ruban : toujours pleine largeur
        q = tk.patch(tc, W, H, band, 1.0, now=tk.t0 + k * 0.37)
        assert q.src.shape[1] == W
    print("2. défilement continu, toujours sur toute la largeur")

    p = tk.patch(dict(tc, position="haut", size=48), W, H, band, 1.0)
    assert p.y == 0 and tk.h > 60
    p = tk.patch(dict(tc, opacity=0), W, H, band, 1.0)
    frame = np.full((H, W, 3), 200, np.uint8)
    p.blend(frame)
    assert frame[p.y + tk.h // 2, :, :].min() < 200          # texte visible
    print("3. en haut, taille réglable, fond transparent")

    t0 = time.perf_counter()
    f = np.zeros((H, W, 3), np.uint8)
    for k in range(60):
        tk.patch(tc, W, H, band, 1.0, now=tk.t0 + k / 30).blend(f)
    ms = (time.perf_counter() - t0) / 60 * 1000
    assert ms < 15, ms
    print("4. %.1f ms par image (1080p)" % ms)

    # 5. reglages : enregistrement et bouton de la fenetre principale
    from stationlive import ui
    cfg = copy.deepcopy(config.DEFAULT_CONFIG)

    class St:
        encoders = []
    dlg = ui.SettingsDialog(cfg, St())
    dlg.tk_enabled.setChecked(True)
    dlg.tk_rows[0][1].setText("73 de F4GOP")
    dlg.tk_pos.setCurrentIndex(dlg.tk_pos.findData("haut"))
    dlg.tk_speed.setCurrentIndex(dlg.tk_speed.findData("rapide"))
    dlg.tk_opacity.setValue(55)
    dlg.accept()
    t = cfg["ticker"]
    assert t["enabled"] and t["messages"][0]["text"] == "73 de F4GOP" and t["position"] == "haut"
    assert t["speed"] == "rapide" and t["opacity"] == 55 and t["messages"][1]["color"] == "#FFBF00"
    print("5. réglages enregistrés :", t["messages"][0], t["position"], t["speed"])
    print("BANDEAU OK")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
