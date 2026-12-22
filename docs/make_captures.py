"""Captures d'écran des nouvelles fonctions pour le guide PDF (docs/images/<lang>_*.png).

    python docs/make_captures.py fr      (puis en)   -> docs/images/fr_*.png
    python docs/make_captures.py all                 -> les deux langues

Fenêtre réelle de LiveCam (Qt hors écran) : postes simulés, la caméra montre une photo de la station
(docs/images/principal_deux_cameras.jpg), météo fixe (pas d'Internet nécessaire).
Il faut : pip install PySide6 opencv-python-headless numpy pyserial
"""
import json
import os
import subprocess
import sys
import tempfile
import time

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(D)
IMG = os.path.join(D, "images")


def trim(path, margin=10):
    """Retire le bas vide d'un onglet des réglages (lignes toutes de la couleur du fond)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    w, h = im.size
    bg = im.getpixel((w // 2, h - 4))
    px = im.load()
    y = h - 4
    while y > 60 and all(max(abs(a - b) for a, b in zip(px[x, y], bg)) < 8 for x in range(4, w - 4, 3)):
        y -= 1
    im.crop((0, 0, w, min(h, y + margin))).save(path)


def run(lang):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["TZ"] = "Europe/Paris"       # heure locale de l'horloge UTC
    if hasattr(time, "tzset"):
        time.tzset()
    tmp = tempfile.mkdtemp()
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tmp
    os.makedirs(os.path.join(tmp, "LiveCamF4GOP"))
    with open(os.path.join(tmp, "LiveCamF4GOP", "config.json"), "w", encoding="utf-8") as f:
        json.dump({"language": lang, "check_updates": False}, f)      # langue lue au démarrage
    sys.path.insert(0, ROOT)

    import cv2
    from PySide6.QtCore import QPointF, QUrl, Qt, QMimeData
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication, QTabWidget

    from stationlive import i18n
    i18n.setup()                            # avant les autres modules (textes traduits à l'import)
    from stationlive import cat, config, sources, weather
    from stationlive.i18n import tr

    # --- la caméra montre une photo de la station (caméra 2 de la capture du guide)
    photo = cv2.imread(os.path.join(IMG, "principal_deux_cameras.jpg"))[245:494, 449:892]
    photo = cv2.resize(photo, (1280, 720), interpolation=cv2.INTER_CUBIC)

    def photo_run(self):
        while not self.stop_event.is_set():
            self.publish(photo.copy())
            self.stop_event.wait(1 / 15)
    sources.TestSource.run = photo_run

    # --- météo fixe
    weather.Weather.fetch = lambda self: {
        "temp": 8, "humidity": 82, "wind": 14, "wind_dir": 240, "pressure": 1018,
        "text": tr("Peu nuageux"), "icon": "soleil_nuage", "time": time.time(), "place": "Flers"}

    app = QApplication.instance() or QApplication([])
    from PySide6.QtCore import QLibraryInfo, QTranslator
    qt_tr = QTranslator(app)                # boutons de Qt (Annuler...) traduits, comme dans station_live.py
    if qt_tr.load("qtbase_" + lang, QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(qt_tr)
    from stationlive.ui import MainWindow, SettingsDialog
    cfg = config.load_config()
    cfg.update(demo_rigs=True, scene="camera", active_cameras=[0])
    cfg["cameras"][0]["source"] = "test"
    cfg["screen"]["enabled"] = False
    cfg["weather"]["enabled"] = True
    r1, r2 = cfg["rigs"][0], cfg["rigs"][1]
    fr = lang == "fr"
    r1.update(antenna="Dipôle 40 m" if fr else "40 m dipole", power_auto=False, power=100)
    r2.update(antenna="Yagi 3 él." if fr else "3-el. Yagi", power_auto=False, power=50)
    t = cfg["ticker"]
    t["messages"][0]["text"] = "Bienvenue sur la station F4GOP" if fr else "Welcome to the F4GOP station"
    t["messages"][1]["text"] = "QSL via bureau ou eQSL" if fr else "QSL via bureau or eQSL"
    t["messages"][2]["text"] = "73 !"
    win = MainWindow(cfg, cat.Journal())
    win.resize(1280, 800)
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def video(name, band_only=False):
        """Image de l'aperçu seule (sans le fond gris autour)."""
        wait(0.6)
        pv = win.preview
        ox, oy, k, st = pv._geom()
        pix = pv.grab()
        w, h = st.W * k, st.H * k
        if band_only:                       # le bas de l'image : bandeau des postes
            pix = pix.copy(int(ox), int(oy + h * 0.80), int(w), int(h * 0.20))
        else:
            pix = pix.copy(int(ox), int(oy), int(w), int(h))
        pix.save(os.path.join(IMG, "%s_%s.jpg" % (lang, name)), "JPG", 90)     # photo : jpg, PDF plus léger

    def window(name):
        wait(0.6)
        win.grab().save(os.path.join(IMG, "%s_%s.jpg" % (lang, name)), "JPG", 90)

    def settings(idx, name):
        dlg = SettingsDialog(cfg, win.station, win)
        tabs = dlg.findChild(QTabWidget)
        tabs.setCurrentIndex(idx)
        dlg.resize(1000, 600)
        dlg.show()
        wait(0.8)
        out = os.path.join(IMG, "%s_reglages_%s.png" % (lang, name))
        tabs.grab().save(out)
        trim(out)
        dlg.reject()

    wait(5)
    cfg["ticker"]["enabled"] = True
    win.refresh_extra_buttons()
    for k in ("sourire", "coeur", "73"):
        win.fire_emote(k)
    wait(1.4)
    window("principal_nouveau")             # fenêtre avec les nouveaux boutons
    cfg["ticker"]["enabled"] = False
    win.refresh_extra_buttons()

    # réactions
    from stationlive import emotes
    for k in emotes.KINDS:
        win.fire_emote(k)
    wait(1.3)
    video("reactions")
    wait(3.5)

    # puissance et antenne dans le bandeau
    video("bandeau_puissance", band_only=True)

    # guirlande de Noël
    cfg["frame"].update(enabled=True, style="noel")
    win.refresh_extra_buttons()
    wait(1.5)
    video("contour_noel")
    cfg["frame"]["enabled"] = False
    win.refresh_extra_buttons()

    # zoom 200 % puis image réduite en haut à droite
    cfg["weather"]["enabled"] = False
    cfg["cameras"][0]["zoom"] = {"z": 2.0, "cx": 0.45, "cy": 0.55}
    video("zoom_200")
    cfg["cameras"][0]["zoom"] = {"z": 0.6, "cx": 0.69, "cy": 0.31}
    video("zoom_reduit")
    cfg["cameras"][0]["zoom"] = {"z": 1.0, "cx": 0.5, "cy": 0.5}

    # image collée (Ctrl+V) avec son cadre et le carré orange
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(os.path.join(D, "logo.png"))])
    QApplication.clipboard().setMimeData(mime)
    win.paste_image()
    cfg["images"]["colle"]["size"] = 22
    wait(1)
    r = win.preview.box_on_screen("colle")
    p = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    ev = QMouseEvent(QMouseEvent.MouseMove, p, win.preview.mapToGlobal(p), Qt.NoButton, Qt.NoButton,
                     Qt.NoModifier)
    QApplication.sendEvent(win.preview, ev)
    video("image_collee")
    win.remove_pasted_image()

    def hover(key, tip=False):
        """Souris sur un élément de l'aperçu : cadre pointillé, carré orange (et rond de la pointe)."""
        wait(0.6)
        if tip:
            p = QPointF(*win.preview.tip_on_screen()[:2])
        else:
            r = win.preview.box_on_screen(key)
            p = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
        ev = QMouseEvent(QMouseEvent.MouseMove, p, win.preview.mapToGlobal(p), Qt.NoButton, Qt.NoButton,
                         Qt.NoModifier)
        QApplication.sendEvent(win.preview, ev)

    def dialog(dlg, name):
        dlg.show()
        wait(0.6)
        dlg.grab().save(os.path.join(IMG, "%s_%s.png" % (lang, name)))
        dlg.accept()

    # bulle de texte (0.16) : pointe dirigée vers le poste, puis sa fenêtre
    from stationlive.ui import BubbleDialog, ClockDialog
    b = cfg["images"]["bulle"]
    b.update(enabled=True, corner="libre", pos=[0.52, 0.10], size=34, tip=[-0.08, 0.36],
             text="Bonjour à tous,\nQRV sur 40 m !" if fr else "Hello everyone,\nQRV on 40 m!")
    hover("bulle")
    video("bulle")
    dialog(BubbleDialog(b, win), "bulle_fenetre")
    b["enabled"] = False

    # horloge UTC (0.18) et sa fenêtre
    h = cfg["images"]["horloge"]
    h.update(enabled=True, corner="libre", pos=[0.72, 0.13], size=24, seconds=True, date=True)
    cfg["weather"]["enabled"] = True
    hover("horloge")
    video("horloge")
    dialog(ClockDialog(h, win), "horloge_fenetre")
    h["enabled"] = False
    cfg["weather"]["enabled"] = False

    # décodeur morse (0.19) : bouton Essai, puis le texte en bande et la fenêtre sur la vidéo
    m = cfg["images"]["morse"]
    win.toggle_extra("morse", True)
    win.open_morse()
    mw = win.morse_win
    mw.b_test.click()
    t0 = time.time()
    while not win.cw.tail(100).rstrip().endswith(" K") and time.time() - t0 < 25:
        wait(0.1)
    wait(0.4)
    mw.grab().save(os.path.join(IMG, "%s_morse_fenetre.png" % lang))
    win.preview.leaveEvent(None)
    video("morse_bande")
    m["pos"], m["corner"] = [0.02, 0.03], "libre"
    mw.panel.setChecked(True)
    wait(0.6)
    video("morse_video")
    mw.close()
    win.toggle_extra("morse", False)

    # carte QSL (0.20) : image de la caméra, puis image importée (docs/images/station_f4gop.jpg)
    from stationlive import qsl
    cfg["cameras"][0]["zoom"] = {"z": 1.0, "cx": 0.5, "cy": 0.5}
    cfg["appearance"].update(call_color="#FFFF00", loc_color="#3DDC91")
    cfg["qsl"]["name"] = "Denis, La Lande-Patry, France"
    win.open_qsl()
    q = win.qsl_win
    q.rig.setCurrentIndex(0)
    q.his.setText("F1XYZ")
    q.rst.setText("59")
    q.shot = q.camera_image()
    q.update_photo_button()
    q.refresh()
    wait(0.6)
    q.grab().save(os.path.join(IMG, "%s_qsl_camera.jpg" % lang), "JPG", 92)
    q.load_import(os.path.join(IMG, "station_f4gop.jpg"))
    q.src_file.setChecked(True)
    wait(0.6)
    q.grab().save(os.path.join(IMG, "%s_qsl_importee.jpg" % lang), "JPG", 92)
    card = qsl.card_image(q.data(), q.photo(), q.frame(), (1200, 771), **q.colors())
    card.save(os.path.join(IMG, "%s_qsl_carte.jpg" % lang), "JPG", 90)
    q.close()
    cfg["appearance"].update(call_color="", loc_color="")

    # réglages
    cfg["weather"]["text_color"] = "#FFD24A"
    settings(1, "postes")
    settings(6, "meteo")
    settings(7, "bandeau")
    settings(8, "reactions")
    cfg["frame"].update(enabled=True, style="noel")
    settings(9, "contour")
    win.station.stop()
    print("captures %s : OK" % lang)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg == "all":
        for lg in ("fr", "en"):
            subprocess.check_call([sys.executable, os.path.abspath(__file__), lg])
    else:
        run(arg)
        os._exit(0)
