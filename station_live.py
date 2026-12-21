#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LiveCam F4GOP - diffusion en direct de la station radio vers Twitch,
sans OBS : cameras, ecran, bandeau des postes Kenwood (CAT), son, encodage.

Auteur  : Denis F4GOP - f4gop.denis@gmail.com
Licence : MIT

    python station_live.py            -> programme normal
    python station_live.py --debug    -> trames CAT dans le journal
"""
import os
import sys

# Programme Linux fabrique par PyInstaller : LD_LIBRARY_PATH pointe vers ses bibliotheques. On remet
# celui du systeme pour les programmes lances (ffmpeg, rigctld, mise a jour) : ils utiliseraient
# sinon nos bibliotheques au lieu des leurs. LiveCam lui-meme a deja charge les siennes.
if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
    if "LD_LIBRARY_PATH_ORIG" in os.environ:
        os.environ["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH_ORIG"]
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)

from stationlive import qtcompat

QT_API = qtcompat.install()          # PySide6 (Windows 10/11, Linux) ou PySide2 (Windows 7/8)

from stationlive import i18n

LANG = i18n.setup()                  # avant les autres modules : leurs textes sont traduits a l'import

import argparse
import faulthandler
import sys
import threading
import time
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from stationlive.cat import Journal
from stationlive.config import (APP_NAME, VERSION, config_path, crash_log_path, load_config,
                                log_exception)


def _qt_translations(app):
    """Boutons standard de Qt (OK, Annuler, Oui, Non...) dans la langue choisie."""
    try:
        from PySide6.QtCore import QLibraryInfo, QTranslator
        try:
            folder = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
        except AttributeError:                       # Qt 5
            folder = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
        t = QTranslator(app)
        if t.load("qtbase_" + i18n.current, folder):
            app.installTranslator(t)
            app._lc_translator = t                   # garder une reference
    except Exception:
        pass


def install_crash_log(journal):
    """Toute erreur (meme un plantage de Windows sans message) est ecrite dans crash.log."""
    f = open(crash_log_path(), "a", encoding="utf-8")
    f.write("\n----- demarrage %s  v%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION))
    f.flush()
    faulthandler.enable(file=f, all_threads=True)     # plantages natifs (son, camera...)

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log_exception(text)
        journal.write(i18n.tr("ERREUR : %s (détail dans crash.log)") % exc)

    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)
    return f
from stationlive.ui import MainWindow


def selftest(path):
    """Autotest (fabrication sur GitHub) : chaque partie importante, sans radio ni camera."""
    import copy
    import os
    lines, ok = [], True

    def check(name, fn):
        nonlocal ok
        try:
            r = fn()
            lines.append("%s -> OK %s" % (name, r or ""))
        except Exception as e:
            ok = False
            lines.append("%s -> ECHEC %s" % (name, e))

    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    from stationlive import cat, config, core, extras, overlay, rigs, updater, weather

    def t_rigctld():
        import subprocess
        exe = rigs.find_rigctld()
        if not exe:
            raise RuntimeError("rigctld introuvable")
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20,
                             creationflags=0x08000000 if sys.platform == "win32" else 0)
        return (out.stdout or out.stderr).strip().splitlines()[0]

    def t_overlay():
        st = {"callsign": "F4GOP", "locator": "IN98QR", "active": 0, "rigs": [
            {"label": "TS-990S", "connected": True, "freq": 14205000, "mode": "USB", "tx": True,
             "segments": 9, "s_text": "S9", "last_change": 0}]}
        n = len(overlay.OverlayRenderer(1280, 720).render(st))
        wd = dict(weather.parse_current({"current": {"temperature_2m": 7, "weather_code": 61}}), place="Flers")
        w = extras.weather_patch(wd, {}, "haut-gauche", 1280, 720, 150, 0.67)
        if n != 2 or w is None:
            raise RuntimeError("bandeau ou meteo non dessines")
        return "(bandeau, ON AIR, meteo)"

    def t_station():
        cfg = copy.deepcopy(config.DEFAULT_CONFIG)
        cfg.update(demo_rigs=True, check_updates=False)
        cfg["cameras"][0]["source"] = "test"
        cfg["screen"]["monitor"] = "test"
        cfg["weather"]["enabled"] = False
        for ch in cfg["audio"]["channels"]:
            ch["device"] = ""
        stn = core.Station(cfg, cat.Journal())
        stn.start()
        import time
        time.sleep(3)
        img, state = stn.latest, stn.rig_state()
        stn.stop()
        if img is None or not all(r["connected"] for r in state["rigs"]):
            raise RuntimeError("image ou postes simules absents")
        return "(image %dx%d, %d postes simules)" % (img.shape[1], img.shape[0], len(state["rigs"]))

    lines.append("LiveCam F4GOP %s - autotest (Python %s, %s)" % (config.VERSION, sys.version.split()[0], QT_API))
    check("Liste des postes Hamlib %s" % rigs.HAMLIB_VERSION, lambda: "(%d postes)" % len(rigs.HAMLIB))
    check("Hamlib rigctld integre", t_rigctld)
    check("Bandeau et meteo", t_overlay)

    def t_morse():                      # 0.19.0 : decodeur morse
        from stationlive import morse
        d = morse.MorseDecoder()
        import numpy as np
        snd = np.concatenate([np.zeros(24000, np.float32), morse.encode("CQ DE F4GOP K", 22, 650, amp=0.3),
                              np.zeros(48000, np.float32)])
        for i in range(0, len(snd), 960):
            d.feed(snd[i:i + 960])
        txt = d.tail(100).strip()
        if txt != "CQ DE F4GOP K":
            raise RuntimeError("decode : %r" % txt)
        return "(%s, %d WPM)" % (txt, round(d.wpm))
    check("Decodeur morse", t_morse)
    def t_logo():
        from stationlive import extras
        img = extras.load_qimage(extras.LOGO_PATH)
        if img is None or not os.path.isfile(extras.ICON_PATH):
            raise RuntimeError("logo ou icone absents")
        frame = extras.pause_frame(extras.LOGO_PATH, "F4GOP", 1280, 720, None, "IN98QR", (0, 570))
        extras.pause_frame("", "F4GOP", 1280, 720, None, "IN98QR", (0, 570))
        return "(logo %dx%d, ecran pause %dx%d)" % (img.width(), img.height(), frame.shape[1], frame.shape[0])

    check("Logo LiveCam et ecran pause", t_logo)

    def t_ffmpeg():
        import subprocess
        from stationlive import encoder
        exe = encoder.find_ffmpeg()
        if not exe or os.path.dirname(os.path.abspath(exe)) != os.path.abspath(encoder.app_dir()):
            raise RuntimeError("FFmpeg pas fourni avec le programme (%s)" % exe)
        out = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=60,
                             creationflags=0x08000000).stdout
        if "libx264" not in out:
            raise RuntimeError("FFmpeg sans libx264")
        return "(%s, libx264)" % encoder.ffmpeg_version(exe)

    if updater.LEGACY:                      # Windows 7 / 8 : FFmpeg fourni dans le zip
        check("FFmpeg fourni (Windows 7)", t_ffmpeg)
    check("Composition video (postes et camera simules)", t_station)
    check("Mise a jour : numeros de version", lambda: updater.newer("v0.2.1", "0.2.0") or (_ for _ in ()).throw(
        RuntimeError("comparaison fausse")))
    lines.append("RÉSULTAT : %s" % ("OK" if ok else "ÉCHEC"))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=APP_NAME)
    ap.add_argument("--debug", action="store_true", help="trames CAT dans le journal")
    ap.add_argument("--screenshot", help=argparse.SUPPRESS)   # capture de la fenetre (essais)
    ap.add_argument("--selftest", help=argparse.SUPPRESS)     # autotest (fabrication sur GitHub)
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest(args.selftest))

    app = QApplication(sys.argv)
    _qt_translations(app)
    app.setApplicationName(APP_NAME)
    from PySide6.QtGui import QIcon
    from stationlive.extras import ICON_PATH
    app.setWindowIcon(QIcon(ICON_PATH))
    cfg = load_config()
    journal = Journal()
    journal.write(i18n.tr("%s v%s - réglages : %s") % (APP_NAME, VERSION, config_path()))
    crash_file = install_crash_log(journal)   # garde le fichier ouvert pour faulthandler
    default_style = app.style().objectName()     # style de Windows, pour le theme "Systeme"
    from stationlive.theme import remember_system_look
    remember_system_look(app)                     # couleurs de Windows (clair ou sombre)
    win = MainWindow(cfg, journal, args.debug, default_style)
    win.resize(1280, 760)
    win.show()

    if args.screenshot:
        def shot():
            win.grab().save(args.screenshot)
            win.station.stop()
            app.quit()
        QTimer.singleShot(5000, shot)
    code = app.exec()
    # filet de securite : si une camera ou un fil bloque la fermeture, le programme se termine
    # quand meme (sinon la mise a jour attendrait et LiveCam ne redemarrerait pas)
    t = threading.Timer(5.0, lambda: os._exit(code))
    t.daemon = True
    t.start()
    sys.exit(code)


if __name__ == "__main__":
    main()
