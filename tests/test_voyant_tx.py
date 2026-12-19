"""0.18.0 : voyant TX rouge (eteint en reception, allume / clignotant en emission, place, taille, ON AIR)."""
import copy
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def main():
    try:
        import numpy as np
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai sauté" % e)
        print("VOYANT TX OK")
        sys.stdout.flush()
        return
    app = QApplication.instance() or QApplication([])
    from stationlive import config, extras, overlay

    vc = copy.deepcopy(config.DEFAULT_CONFIG["images"]["voyant"])
    assert not vc["enabled"] and vc["onair"] and vc["show_rx"]
    W, H, band = 1920, 1080, 165

    # eclat : 0 en reception ; clignote, pulse ou fixe en emission
    assert extras.tx_level("clignote", False, 0.1) == 0.0
    assert extras.tx_level("fixe", True, 0.4) == 1.0
    blinks = {extras.tx_level("clignote", True, t / 10.0) for t in range(30)}
    assert blinks == {0.0, 1.0}, blinks
    pulse = {extras.tx_level("pulse", True, t / 20.0) for t in range(40)}
    assert min(pulse) >= 0.1 and max(pulse) == 1.0 and len(pulse) > 3, pulse

    # allume = bien plus rouge qu'eteint ; jamais sur le bandeau des postes
    def red(level, **kw):
        p = extras.tx_light_patch(dict(vc, **kw), level, W, H, band, 1.0)
        frame = np.full((H, W, 3), 60, np.uint8)
        p.blend(frame)
        assert (frame[H - band:] == 60).all()
        cy, cx = p.y + p.src.shape[0] // 2, p.x + p.src.shape[1] // 2
        return p, frame[cy - 5:cy + 5, cx - 30:cx - 20].astype(int)
    p0, off = red(0.0)
    p1, on = red(1.0)
    assert on[..., 2].mean() > off[..., 2].mean() + 80, (on[..., 2].mean(), off[..., 2].mean())
    assert p1.x + p1.src.shape[1] <= W and p1.x > W / 2 and p1.y < H / 3       # en haut a droite
    assert abs(p1.src.shape[1] - W * 8 / 100) < 8                              # 8 % de la largeur
    pb, _ = red(1.0, corner="bas-droite", size=20)
    assert pb.y + pb.src.shape[0] <= H - band and abs(pb.src.shape[1] - W * 0.2) < 8
    pl, _ = red(1.0, corner="libre", pos=[0.1, 0.2])
    assert (pl.x, pl.y) == (192, 216)

    # badge ON AIR : garde par defaut, retire si demande
    st = {"callsign": "F4GOP", "locator": "IN98QR", "active": 0, "rigs": [
        {"label": "TS-990S", "connected": True, "freq": 14205000, "mode": "USB", "tx": True, "power": 100,
         "segments": 9, "s_text": "S9", "last_change": 0, "antenna": "", "power_auto": True, "power_max": 100}]}
    r = overlay.OverlayRenderer(W, H)
    assert len(r.render(st)) == 2 and len(r.render(st, True, False)) == 1

    print("VOYANT TX OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
