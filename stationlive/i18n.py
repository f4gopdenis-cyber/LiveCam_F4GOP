"""Langues de LiveCam F4GOP.

Les textes du programme sont ecrits en francais et passent par tr("texte francais").
Chaque langue a son fichier stationlive/lang/<code>.json : { "texte francais": "traduction" }.
Ajouter une langue = ajouter un fichier (et son nom dans LANGUAGES).
La langue est choisie au demarrage (Reglages > Station > Langue, sinon celle du systeme), avant
l'import des autres modules : un changement demande de relancer LiveCam."""
import json
import os
import sys

LANGUAGES = [("fr", "Français"), ("en", "English"), ("de", "Deutsch"), ("es", "Español"), ("it", "Italiano")]
CODES = [c for c, _ in LANGUAGES]
_table = {}
current = "fr"


def lang_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang")


def system_language():
    """Code a 2 lettres de la langue de Windows / Linux (fr si inconnue)."""
    code = ""
    if sys.platform == "win32":
        try:
            import ctypes
            import locale
            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            code = locale.windows_locale.get(lcid, "")
        except Exception:
            code = ""
    if not code:
        for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
            if os.environ.get(var):
                code = os.environ[var]
                break
    code = (code or "").split(":")[0].split("_")[0].split(".")[0].lower()
    return code if code in CODES else ("en" if code and code != "c" and code != "posix" else "fr")


def configured_language():
    """Langue choisie dans les reglages (lus directement : appele avant tout le reste)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    for folder in ("LiveCamF4GOP", "StationLiveF4GOP"):
        try:
            with open(os.path.join(base, folder, "config.json"), encoding="utf-8") as f:
                lang = json.load(f).get("language", "auto")
            break
        except (OSError, ValueError, AttributeError):
            lang = None
    else:
        lang = None
    if lang is None:
        return system_language()     # premier lancement
    return system_language() if lang in ("", "auto") else lang


def load(code):
    """Charge la langue code (fr = textes d'origine)."""
    global _table, current
    current = code if code in CODES else "fr"
    _table = {}
    if current != "fr":
        try:
            with open(os.path.join(lang_dir(), current + ".json"), encoding="utf-8") as f:
                _table = json.load(f)
        except (OSError, ValueError):
            _table = {}
    return current


def setup():
    return load(configured_language())


def tr(text):
    """Traduction de text (texte francais) dans la langue choisie."""
    return _table.get(text) or text
