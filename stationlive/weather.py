# -*- coding: utf-8 -*-
"""Meteo locale (Open-Meteo : gratuit, sans inscription ni cle)."""
import json
import threading
import time
import urllib.parse
import urllib.request
from .i18n import tr

API = "https://api.open-meteo.com/v1/forecast"
GEO = "https://geocoding-api.open-meteo.com/v1/search"
UA = {"User-Agent": "LiveCam-F4GOP"}

# codes meteo WMO -> (texte, icone)
WMO = {0: (tr("Ciel clair"), "soleil"), 1: (tr("Peu nuageux"), "soleil_nuage"), 2: (tr("Éclaircies"), "soleil_nuage"),
       3: (tr("Couvert"), "nuage"), 45: (tr("Brouillard"), "brouillard"), 48: (tr("Brouillard givrant"), "brouillard"),
       51: (tr("Bruine"), "pluie"), 53: (tr("Bruine"), "pluie"), 55: (tr("Bruine forte"), "pluie"),
       56: (tr("Bruine verglaçante"), "pluie"), 57: (tr("Bruine verglaçante"), "pluie"),
       61: (tr("Pluie faible"), "pluie"), 63: (tr("Pluie"), "pluie"), 65: (tr("Forte pluie"), "pluie"),
       66: (tr("Pluie verglaçante"), "pluie"), 67: (tr("Pluie verglaçante"), "pluie"),
       71: (tr("Neige faible"), "neige"), 73: (tr("Neige"), "neige"), 75: (tr("Forte neige"), "neige"), 77: (tr("Neige"), "neige"),
       80: (tr("Averses"), "pluie"), 81: (tr("Averses"), "pluie"), 82: (tr("Fortes averses"), "pluie"),
       85: (tr("Averses de neige"), "neige"), 86: (tr("Averses de neige"), "neige"),
       95: (tr("Orage"), "orage"), 96: (tr("Orage et grêle"), "orage"), 99: (tr("Orage et grêle"), "orage")}

DIRS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"]


def wind_dir(deg):
    if tr("O") != "O":       # points cardinaux de la langue (O = ouest en francais, W en anglais...)
        return [tr("dir:" + d) for d in DIRS][int((float(deg) % 360) / 22.5 + 0.5) % 16]
    return DIRS[int((float(deg) % 360) / 22.5 + 0.5) % 16]


def locator_to_latlon(loc):
    """Centre d'un carre Maidenhead (4 ou 6 caracteres)."""
    loc = (loc or "").strip().upper()
    if len(loc) < 4:
        return None
    try:
        lon = (ord(loc[0]) - 65) * 20 - 180 + int(loc[2]) * 2
        lat = (ord(loc[1]) - 65) * 10 - 90 + int(loc[3])
        if len(loc) >= 6:
            lon += (ord(loc[4]) - 65) * (2 / 24) + 1 / 24
            lat += (ord(loc[5]) - 65) * (1 / 24) + 1 / 48
        else:
            lon += 1
            lat += 0.5
        return round(lat, 4), round(lon, 4)
    except (ValueError, IndexError):
        return None


def geocode(name, timeout=8):
    """Recherche d'une ville -> liste de (nom affiche, lat, lon)."""
    q = urllib.parse.urlencode({"name": name, "count": 5, "language": "fr", "format": "json"})
    req = urllib.request.Request(GEO + "?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    out = []
    for res in data.get("results", []) or []:
        label = ", ".join(x for x in (res.get("name"), res.get("admin2") or res.get("admin1"),
                                      res.get("country_code")) if x)
        out.append((label, res["latitude"], res["longitude"], res.get("name", name)))
    return out


def parse_current(data):
    c = data.get("current", {})
    code = int(c.get("weather_code", 0))
    text, icon = WMO.get(code, ("", "nuage"))
    if not c.get("is_day", 1) and icon in ("soleil", "soleil_nuage"):
        icon = "lune" if icon == "soleil" else "lune_nuage"
    return {"temp": c.get("temperature_2m"), "humidity": c.get("relative_humidity_2m"),
            "wind": c.get("wind_speed_10m"), "wind_dir": c.get("wind_direction_10m"),
            "pressure": c.get("pressure_msl"), "text": text, "icon": icon, "time": time.time()}


class Weather(threading.Thread):
    """Interroge Open-Meteo toutes les N minutes ; data = derniere meteo (ou None)."""

    def __init__(self, cfg, journal):
        super().__init__(daemon=True)
        self.cfg, self.journal = cfg, journal
        self.stop_event = threading.Event()
        self.data = None
        self.version = 0

    def position(self):
        w = self.cfg["weather"]
        if w.get("lat") is not None and w.get("lon") is not None:
            return float(w["lat"]), float(w["lon"]), w.get("place") or self.cfg.get("locator", "")
        ll = locator_to_latlon(self.cfg.get("locator"))
        return (ll[0], ll[1], self.cfg.get("locator", "")) if ll else (None, None, "")

    def fetch(self):
        lat, lon, place = self.position()
        if lat is None:
            return None
        q = urllib.parse.urlencode({
            "latitude": lat, "longitude": lon, "timezone": "auto", "wind_speed_unit": "kmh",
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m,"
                       "wind_direction_10m,pressure_msl,is_day"})
        req = urllib.request.Request(API + "?" + q, headers=UA)
        with urllib.request.urlopen(req, timeout=10) as r:
            d = parse_current(json.load(r))
        d["place"] = place
        return d

    def run(self):
        warned = False
        while not self.stop_event.is_set():
            if self.cfg["weather"].get("enabled"):
                try:
                    self.data = self.fetch()
                    self.version += 1
                    warned = False
                except Exception as e:
                    # pas d'internet : on garde la derniere meteo 1 h, puis on la retire
                    if self.data and time.time() - self.data["time"] > 3600:
                        self.data = None
                        self.version += 1
                    if not warned:
                        self.journal.write(tr("Météo indisponible (%s) - nouvel essai plus tard") % e)
                        warned = True
                    self.stop_event.wait(120)
                    continue
            minutes = max(5, int(self.cfg["weather"].get("refresh_min", 15)))
            self.stop_event.wait(minutes * 60 if self.cfg["weather"].get("enabled") else 5)

    def refresh_now(self):
        threading.Thread(target=self._once, daemon=True).start()

    def _once(self):
        try:
            self.data = self.fetch()
            self.version += 1
        except Exception as e:
            self.journal.write(tr("Météo indisponible (%s)") % e)

    def stop(self):
        self.stop_event.set()
