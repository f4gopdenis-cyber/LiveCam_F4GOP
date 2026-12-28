# -*- coding: utf-8 -*-
"""Reglages de LiveCam F4GOP (fichier JSON dans %APPDATA%)."""
import copy
import json
import os
import sys
from .i18n import tr

APP_NAME = "LiveCam F4GOP"
VERSION = "0.23.0"

DEFAULT_CONFIG = {
    "callsign": "F4GOP",
    "locator": "IN98QR",
    "demo_rigs": False,
    "check_updates": True,       # mise a jour automatique depuis GitHub
    "skip_version": "",
    "poll_ms": 200,
    "rigctld_path": "",          # vide = recherche automatique de rigctld.exe (Hamlib)
    "rigs": [
        {"enabled": True, "label": "TS-990S", "brand": "Kenwood", "model": "TS-990S", "civ": "",
         "host": "", "tcp": 0, "port": "COM3" if sys.platform == "win32" else "/dev/ttyUSB0",
         "baud": 115200, "rtscts": False, "s9_raw": 35, "max_raw": 70,
         "antenna": "", "power_auto": True, "power": 0, "power_max": 200},
        {"enabled": True, "label": "TS-890", "brand": "Kenwood", "model": "TS-890S", "civ": "",
         "host": "", "tcp": 0, "port": "COM5" if sys.platform == "win32" else "/dev/ttyUSB1",
         "baud": 115200, "rtscts": False, "s9_raw": 35, "max_raw": 70,
         "antenna": "", "power_auto": True, "power": 0, "power_max": 100},
        # 0.8.0 : 3e poste, pas utilisé au départ
        {"enabled": False, "label": "IC-7300", "brand": "Icom", "model": "IC-7300", "civ": "",
         "host": "", "tcp": 0, "port": "COM7" if sys.platform == "win32" else "/dev/ttyUSB2",
         "baud": 19200, "rtscts": False, "s9_raw": 120, "max_raw": 241,
         # 0.13.0 : antenne et puissance dans le bandeau (power = W tapés, power_max = pour les %)
         "antenna": "", "power_auto": True, "power": 0, "power_max": 100},
    ],
    # source : numero de webcam ("0", "1"...), adresse rtsp:// ou http://, ou "test"
    "cameras": [
        {"name": tr("Caméra 1"), "source": "0", "width": 1280, "height": 720, "fps": 30, "mirror": False},
        {"name": tr("Caméra 2"), "source": "", "width": 1280, "height": 720, "fps": 30, "mirror": False},
    ],
    "active_cameras": [0],       # cameras activees (0, 1 ou les 2)
    "dual_layout": "side",       # 2 cameras : "side" = cote a cote, "pip" = incrustation
    "language": "auto",                       # auto = langue du systeme ; fr, en, de, es, it
    "dual_swap": False,
    "pip": {"pos": None, "size": 30},          # camera incrustee : position (fraction) et largeur en %
    "cam_rotate": 0,                           # 0.8.0 : « Tourner » : camera mise en grand
    "meter_rig": None,                         # poste du grand vu-metre (None = automatique)          # True = camera 2 en grand / a gauche
    # monitor : numero d'ecran (1 = principal) ou "test" ; crop = [x, y, largeur, hauteur], 0 = tout
    "screen": {"enabled": True, "monitor": 1, "crop": [0, 0, 0, 0], "fps": 15},
    "scene": "camera",          # camera | side
    "audio": {
        "channels": [
            # peripheriques de la station F4GOP (ignores s'ils n'existent pas sur le PC)
            # 0.8.0 : Poste 1 = TS-990S et Poste 2 = TS-890, comme les postes (c'était inversé)
            {"label": tr("Poste 1"), "device": "TS-990 (USB Audio CODEC )", "gain": 1.0, "muted": False},
            {"label": tr("Poste 2"), "device": "TS-890 (2- USB AUDIO  CODEC)", "gain": 1.0, "muted": False},
            {"label": tr("Poste 3"), "device": "", "gain": 1.0, "muted": False},
            {"label": tr("Micro"), "device": "Microphone (NewEye 62)", "gain": 1.0, "muted": False},
        ]
    },
    "appearance": {
        "theme": "Système (Windows)",
        "custom": {"bg": "#202020", "text": "#E6E6E6", "accent": "#3DDC97", "auto_text": True},
        "freq_color": "",              # vide = couleur normale du texte
        "freq_in_window": True,
        "freq_in_stream": True,
        "call_color": "",              # vide = blanc d'origine
        "loc_color": "",               # vide = gris d'origine
        "band_active_only": False,     # 0.8.0 : bandeau du direct : seulement le poste actif
    },
    # meteo Open-Meteo ; lat/lon vides = calcul depuis le locator
    "weather": {
        "enabled": True, "place": "Flers", "lat": 48.7489, "lon": -0.5694,
        "corner": "haut-gauche", "pos": None, "scale": 100, "opacity": 100, "refresh_min": 15,
        "text_color": "",              # 0.15.0 : couleur de l'ecriture ; vide = couleurs d'origine
        "show": {"sky": True, "temp": True, "wind": True, "pressure": True, "humidity": False},
    },
    # 0.9.0 : bandeau defilant ; position "bas" (au-dessus du bandeau des postes) ou "haut"
    "ticker": {"enabled": False, "position": "bas", "bg": "#101820", "opacity": 80, "size": 34,
               "speed": "normal", "bold": True, "sep_color": "#3DDC97",
               "messages": [{"text": "", "color": c, "on": True}
                            for c in ("#FFFFFF", "#FFBF00", "#3DDC97", "#5AB4FF", "#FF6B6B")]},
    # 0.10.0 : reactions animees (boutons de la fenetre principale)
    "emotes": {"side": "droite", "size": 100, "count": 3},
    # 0.11.0 : contour decoratif autour de l'image (bouton Contour de la fenetre principale)
    "frame": {"enabled": False, "style": "filet", "color": "#3DDC97", "size": 100, "opacity": 100,
              "bg": "#0A1018"},
    "images": {
        "logo": {"enabled": False, "path": "", "corner": "haut-droite", "pos": None, "size": 16, "opacity": 100},
        # 0.14.0 : image collee (Ctrl+V) dans l'apercu, placee et agrandie a la souris
        "colle": {"enabled": False, "path": "", "corner": "centre", "pos": None, "size": 30, "opacity": 100},
        # 0.16.0 : bulle de texte (style bande dessinee), placee et agrandie a la souris
        "bulle": {"enabled": False, "text": "", "corner": "centre", "pos": None, "size": 30, "opacity": 100,
                  "style": "bulle", "tail": "bas-gauche", "bg": "#FFFFFF", "fg": "#111111", "bold": True,
                  "tip": None},     # 0.16.1 : pointe dirigee a la souris
        # 0.18.0 : horloge UTC (et heure locale) posee sur la video, placee et agrandie a la souris
        "horloge": {"enabled": False, "corner": "bas-droite", "pos": None, "size": 14, "opacity": 100,
                    "fg": "#FFFFFF", "bg": "#101820", "box": True, "font": "Segoe UI", "bold": True,
                    "seconds": False, "local": True, "local_label": "", "date": False},
        # 0.19.0 : decodeur morse (CW) : texte decode sur la video ; channel = son du poste ecoute,
        # freq = note fixe en Hz (0 = trouvee toute seule)
        "morse": {"enabled": False, "corner": "bas-gauche", "pos": None, "size": 45, "opacity": 100,
                  "fg": "#FFD24A", "bg": "#101820", "box": True, "lines": 1, "wpm": True,
                  "channel": 0, "freq": 0, "squelch_db": 12, "filter": "moyen",
                  "spectrum": False,  # spectre au-dessus du texte sur la video
                  "panel": False,     # « comme la fenetre du decodeur » sur la video
                  "full": True},      # bande sur toute la largeur (taille = celle du texte)
        # 0.22.0 : message du tchat Twitch choisi dans la fenetre principale (voir "chat")
        "tchat": {"corner": "bas-gauche", "pos": None, "size": 55, "opacity": 100},
        "slideshow": {"enabled": False, "folder": "", "interval": 10, "corner": "bas-gauche", "pos": None,
                      "size": 25},
        "pause": {"active": False, "path": "", "logo": "",
                  "text1": tr("Je reviens dans quelques minutes"), "text2": tr("73 et merci de votre patience")},
    },
    # 0.20.0 : carte QSL ; source "cam" ou "file" (image importee), cadrage de la photo pour chacune
    "qsl": {"source": "cam", "path": "", "name": "", "message": "", "folder": "",
            "frame_cam": {}, "frame_file": {},
            "colors": {}},      # 0.21.0 : bg, call, accent, text (absent = couleur d'origine)
    # 0.22.0 : tchat Twitch : chaine lue (vide = pas de tchat), duree d'un message sur la video
    # en secondes (0 = jusqu'a ce qu'il soit retire)
    "chat": {"channel": "", "seconds": 15, "send": False},     # send : son message part aussi sur Twitch
    "stream": {
        "server": "rtmp://live.twitch.tv/app",
        "key": "",
        "bandwidth_test": False,
        "resolution": "1280x720",
        "fps": 30,
        "bitrate": 4500,
        "audio_bitrate": 160,
        "audio_delay_ms": 100,   # retard du son pour compenser la latence de la camera
        "encoder": "auto",       # auto | libx264 | h264_nvenc | h264_amf | h264_qsv
        "x264_preset": "veryfast",
        # 0.7.0 : compte Twitch connecté (la clé de stream est relue avant chaque direct)
        # keep_key (0.22.3) : la clé est celle d'une autre chaîne (radio-club...), le compte n'y touche pas
        "twitch": {"login": "", "name": "", "user_id": "", "refresh": "", "client_id": "",
                   "keep_key": False},
    },
}

SCENES = [
    ("camera", tr("Caméra plein écran")),
    ("side", tr("Écran et caméra côte à côte")),
]


OLD_FOLDER = "StationLiveF4GOP"      # nom des reglages avant LiveCam F4GOP (0.2.0)


def config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, "LiveCamF4GOP")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "config.json")


def _migrate_old_name():
    """Premier lancement de LiveCam F4GOP : reprend les reglages de Station Live F4GOP.
    -> True si les reglages ont ete repris."""
    new = config_path()
    old = os.path.join(os.path.dirname(os.path.dirname(new)), OLD_FOLDER, "config.json")
    if os.path.exists(new) or not os.path.isfile(old):
        return False
    try:
        with open(old, encoding="utf-8") as f:
            data = f.read()
        json.loads(data)
        with open(new, "w", encoding="utf-8") as f:
            f.write(data)
        return True
    except (OSError, ValueError):
        return False


def _merge(base, saved):
    """Fusionne les reglages enregistres dans les reglages par defaut."""
    if isinstance(base, dict) and isinstance(saved, dict):
        for k, v in saved.items():
            base[k] = _merge(base[k], v) if k in base else v
        return base
    if isinstance(base, list) and isinstance(saved, list) and base and isinstance(base[0], dict):
        for i, item in enumerate(saved[:len(base)]):
            base[i] = _merge(base[i], item)
        return base
    return saved


def load_config():
    _migrate_old_name()
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    saved = {}
    try:
        with open(config_path(), encoding="utf-8") as f:
            saved = json.load(f)
        # 0.8.0 : 3 sons (Poste 1, Poste 2, Micro) -> « Poste 3 » glissé avant le micro
        chans = (saved.get("audio") or {}).get("channels")
        if isinstance(chans, list) and len(chans) == 3:
            chans.insert(2, copy.deepcopy(DEFAULT_CONFIG["audio"]["channels"][2]))
        cfg = _merge(cfg, saved)
    except (OSError, ValueError):
        pass
    # ancien reglage (une seule camera) -> liste de cameras
    if "active_cameras" not in saved and "active_camera" in saved:
        old = int(saved.get("active_camera", 0))
        cfg["active_cameras"] = [old] if old >= 0 else []
    cfg.pop("active_camera", None)
    # 0.8.3 : retour a 2 cameras (3 webcams saturent l'USB) ; _merge a deja ignore la « Caméra 3 »
    cfg.pop("pip2", None)
    cfg["cam_rotate"] = int(cfg.get("cam_rotate", 0) or 0) % len(cfg["cameras"])
    cfg["active_cameras"] = sorted({int(i) for i in cfg.get("active_cameras", [])
                                    if 0 <= int(i) < len(cfg["cameras"])})
    if "cam_rotate" not in saved and saved.get("dual_swap"):      # 0.8.0 : « Inverser » -> « Tourner »
        cfg["cam_rotate"] = 1
    cfg.pop("dual_swap", None)
    if cfg.get("dual_layout") not in ("side", "pip"):
        cfg["dual_layout"] = "side"
    if cfg.get("scene") not in [k for k, _ in SCENES]:     # ancienne scene retiree
        cfg["scene"] = "camera"
    pz = cfg["images"]["pause"]
    if pz.get("path") and not pz.get("logo"):   # 0.3.1 : « image entiere » -> logo ou image (avec texte)
        pz["logo"], pz["path"] = pz["path"], ""
    lg = cfg["images"]["logo"]
    if not lg.get("path"):                 # 0.3.0 : plus de logo par defaut, il faut choisir son image
        lg["enabled"] = False
    return cfg


def save_config(cfg):
    with open(config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def app_dir():
    """Dossier du programme (a cote du .exe, ou des sources)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def crash_log_path():
    return os.path.join(os.path.dirname(config_path()), "crash.log")


def log_exception(text):
    """Ajoute une erreur dans crash.log (dossier des reglages)."""
    import time
    try:
        with open(crash_log_path(), "a", encoding="utf-8") as f:
            f.write("\n===== %s  v%s\n%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), VERSION, text))
    except OSError:
        pass
