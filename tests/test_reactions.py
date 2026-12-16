"""0.10.0 : reactions animees (dessin, montee, effacement, rendu rapide, reglages)."""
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
        print("REACTIONS OK")
        sys.stdout.flush()
        return
    app = QApplication.instance() or QApplication([])
    from stationlive import config, emotes

    ec = copy.deepcopy(config.DEFAULT_CONFIG["emotes"])
    for k in emotes.KINDS:                                  # chaque emoticone se dessine et bouge
        imgs = []
        for ph in (0.1, 0.25, 0.85):
            a = emotes.render(k, 96, ph)
            assert not a.isNull() and a.width() == 96
            imgs.append(np.frombuffer(a.constBits(), np.uint8).reshape(96, -1).copy())
        assert (imgs[0][:, 3::4] > 0).sum() > 96 * 96 * 0.2, k     # bien rempli
        assert not (np.array_equal(imgs[0], imgs[1]) and np.array_equal(imgs[1], imgs[2])), k   # animee
    print("1. %d émoticônes dessinées et animées" % len(emotes.KINDS))

    W, H, band = 1920, 1080, 110
    r = emotes.Reactions(seed=1)
    assert r.patches(ec, W, H, band, 1.0) == [] and not r.busy()
    t0 = 1000.0
    r.fire("coeur", ec, now=t0)
    r.fire("inconnu", ec, now=t0)                           # ignore
    assert len(r.active) == 3
    ys = []
    for t in (0.5, 1.5, 2.5):
        ps = r.patches(ec, W, H, band, 1.0, now=t0 + t)
        assert len(ps) >= 1
        p = ps[0]
        assert p.x > W * 0.6                                # a droite par defaut
        assert p.y + p.src.shape[0] <= H - band + 1          # jamais sur le bandeau des postes
        ys.append(p.y)
    assert ys[0] > ys[1] > ys[2], ys                        # elle monte
    frame = np.zeros((H, W, 3), np.uint8)
    for p in r.patches(ec, W, H, band, 1.0, now=t0 + 1.0):
        p.blend(frame)
    red = (frame[:, :, 2] > 150) & (frame[:, :, 1] < 90)
    assert red.sum() > 2000, red.sum()
    late = r.patches(ec, W, H, band, 1.0, now=t0 + emotes.LIFE - 0.2)
    assert late and late[0].src.max() < 120                 # presque effacee
    assert r.patches(ec, W, H, band, 1.0, now=t0 + emotes.LIFE + 1) == [] and not r.busy()
    print("2. salve de 3, montée sans toucher le bandeau, effacement puis plus rien")

    r.fire("73", dict(ec, side="gauche", count=1, size=200), now=t0)
    p = r.patches(dict(ec, size=200), W, H, band, 1.0, now=t0 + 1)[0]
    assert p.x < W * 0.4 and p.src.shape[0] > 180
    for k in range(30):
        r.fire(emotes.KINDS[k % len(emotes.KINDS)], dict(ec, count=10), now=t0)
    assert len(r.active) == emotes.MAX_ACTIVE
    print("3. à gauche, taille réglable, pas plus de %d à la fois" % emotes.MAX_ACTIVE)

    r = emotes.Reactions(seed=2)
    for k in emotes.KINDS:
        r.fire(k, ec, now=t0)
    r.patches(ec, W, H, band, 1.0, now=t0 + 0.5)            # premieres images dessinees
    f = np.zeros((H, W, 3), np.uint8)
    t1 = time.perf_counter()
    for k in range(60):
        for p in r.patches(ec, W, H, band, 1.0, now=t0 + 0.5 + k / 30):
            p.blend(f)
    ms = (time.perf_counter() - t1) / 60 * 1000
    assert ms < 15, ms
    print("4. %.1f ms par image avec %d émoticônes (1080p)" % (ms, len(r.active)))

    cfg = config.load_config()
    assert cfg["emotes"]["side"] in ("droite", "centre", "gauche")
    print("5. réglages : %s" % cfg["emotes"])
    print("REACTIONS OK")
    sys.stdout.flush()


main()
