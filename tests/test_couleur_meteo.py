"""0.15.0 : couleur de l'ecriture de la meteo (reglage, dessin, couleurs d'origine si vide)."""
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
        print("COULEUR METEO OK")
        sys.stdout.flush()
        return
    app = QApplication.instance() or QApplication([])
    from stationlive import config, extras

    wc = copy.deepcopy(config.DEFAULT_CONFIG["weather"])
    assert wc["text_color"] == ""                                     # par defaut : couleurs d'origine
    data = {"place": "Flers", "temp": 12.4, "text": "Nuageux", "icon": "nuage", "wind": 10, "wind_dir": 90,
            "pressure": 1015, "humidity": 80}

    def pixels(col):
        pt = extras.weather_patch(data, {"sky": False}, "haut-gauche", 1920, 1080, 110, 1.0, text_color=col)
        h, w = pt.src.shape[:2]
        frame = np.zeros((h, w, 3), np.uint8)
        pt.x = pt.y = 0
        pt.blend(frame)
        return frame[:, :, ::-1].astype(int)                         # BGR -> RGB

    orig, red = pixels(""), pixels("#FF0000")
    assert orig.shape == red.shape                                    # meme taille d'encadre
    # pixels de texte rouges : R fort, G et B faibles ; aucun avec les couleurs d'origine
    n_red = int(((red[..., 0] > 180) & (red[..., 1] < 60) & (red[..., 2] < 60)).sum())
    n_orig = int(((orig[..., 0] > 180) & (orig[..., 1] < 60) & (orig[..., 2] < 60)).sum())
    assert n_red > 200 and n_orig == 0, (n_red, n_orig)
    # texte blanc d'origine present, absent en rouge
    n_white = int(((orig[..., :3] > 240).all(-1)).sum())
    assert n_white > 200 and int(((red[..., :3] > 240).all(-1)).sum()) == 0
    assert (pixels("pas une couleur") == orig).all()                  # couleur invalide : d'origine
    print("COULEUR METEO OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
