# -*- coding: utf-8 -*-
"""Connexion au compte Twitch (LiveCam 0.7.0) : la clé de stream est lue toute seule.

Twitch n'autorise pas un programme à recevoir le mot de passe : l'OM se connecte sur la page
officielle de Twitch (identifiant + mot de passe), avec un code affiché par LiveCam
(« Device Code Flow », client public : pas de secret dans le programme).
LiveCam ne garde que le « jeton de renouvellement » (valable 30 jours sans usage, à usage unique :
chaque usage en donne un nouveau). Droits demandés : lire la clé de stream et, depuis la 0.22.1,
écrire dans le tchat (seulement les messages tapés dans LiveCam).
"""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import netssl
from .i18n import tr

# Client ID de l'application déclarée par F4GOP sur dev.twitch.tv (type Public : pas un secret).
CLIENT_ID = "9r62hpzi5ctsfqoyah0qvi6bebxshs"
SCOPES = "channel:read:stream_key user:write:chat"
ID_URL = "https://id.twitch.tv/oauth2"
API_URL = "https://api.twitch.tv/helix"
TIMEOUT = 8
# page de la clé de stream (Twitch y demande l'identifiant et le mot de passe si besoin)
KEY_PAGE = "https://dashboard.twitch.tv/settings/stream"
_KEY_RX = re.compile(r"^live_\d+_[A-Za-z0-9]{10,}$")


class TwitchError(Exception):
    """Erreur renvoyée par Twitch (message de Twitch dans .message)."""

    def __init__(self, message, status=0):
        super().__init__(message)
        self.message, self.status = message, status


def looks_like_key(text):
    """Une clé de stream Twitch : « live_123456789_AbCdEf… »."""
    return bool(_KEY_RX.match((text or "").strip()))


def client_id(cfg=None):
    """Client ID du programme (ou celui des réglages, pour les essais)."""
    tw = ((cfg or {}).get("stream") or {}).get("twitch") or {}
    return (tw.get("client_id") or CLIENT_ID).strip()


def _call(url, data=None, token=None, cid=None, js=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    if js is not None:
        body = json.dumps(js).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
    req.add_header("User-Agent", "LiveCam-F4GOP")
    if js is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    if cid:
        req.add_header("Client-Id", cid)
    try:
        with netssl.urlopen(req, TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read().decode("utf-8") or "{}")
            msg = j.get("message") or j.get("error") or str(e)
        except Exception:
            msg = str(e)
        raise TwitchError(msg, e.code)


def start_device(cid):
    """1re étape : -> {device_code, user_code, verification_uri, interval, expires_in}."""
    return _call(ID_URL + "/device", {"client_id": cid, "scopes": SCOPES})


def poll_token(cid, device_code):
    """L'OM a-t-il accepté ? -> jetons {access_token, refresh_token…}, ou None s'il n'a pas encore fini."""
    try:
        return _call(ID_URL + "/token", {"client_id": cid, "scopes": SCOPES, "device_code": device_code,
                                         "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    except TwitchError as e:
        if e.status == 400 and e.message in ("authorization_pending", "slow_down"):
            return None
        raise


def refresh(cid, refresh_token):
    """-> nouveaux jetons (l'ancien jeton de renouvellement ne marche plus ensuite)."""
    return _call(ID_URL + "/token", {"client_id": cid, "grant_type": "refresh_token",
                                     "refresh_token": refresh_token})


def account(cid, access_token):
    """-> {user_id, login, name, key} : le compte et sa clé de stream."""
    users = _call(API_URL + "/users", token=access_token, cid=cid).get("data") or []
    if not users:
        raise TwitchError("no user")
    u = users[0]
    keys = _call(API_URL + "/streams/key?broadcaster_id=" + urllib.parse.quote(u["id"]),
                 token=access_token, cid=cid).get("data") or []
    if not keys or not keys[0].get("stream_key"):
        raise TwitchError("no stream key")
    return {"user_id": u["id"], "login": u.get("login", ""), "name": u.get("display_name") or u.get("login", ""),
            "key": keys[0]["stream_key"]}


def wait_login(cid, dev, stop=lambda: False, sleep=time.sleep):
    """Attend que l'OM ait accepté sur la page de Twitch -> jetons, ou None (annulé / code expiré)."""
    interval = max(1, int(dev.get("interval") or 5))
    end = time.time() + int(dev.get("expires_in") or 1800)
    while time.time() < end and not stop():
        tok = poll_token(cid, dev["device_code"])
        if tok:
            return tok
        for _ in range(interval * 10):
            if stop():
                return None
            sleep(0.1)
    return None


_LOCK = threading.Lock()                 # un jeton de renouvellement ne sert qu'une fois : un seul fil a la fois
_ACCESS = {"refresh": None, "token": None}         # dernier jeton d'acces, garde en memoire seulement


def _renew(cid, tw):
    """Nouveau jeton d'acces (verrou deja pris) ; range le nouveau jeton de renouvellement dans tw."""
    try:
        tok = refresh(cid, tw["refresh"])
    except TwitchError as e:
        if e.status in (400, 401):
            tw["refresh"] = ""                     # plus valable (30 jours sans usage) : reconnexion
        raise
    tw["refresh"] = tok.get("refresh_token") or tw["refresh"]
    _ACCESS.update(refresh=tw["refresh"], token=tok["access_token"])
    return tok["access_token"]


def can_send(cfg):
    """Un compte Twitch est-il connecte, pour ecrire dans le tchat ?"""
    return bool(client_id(cfg) and (cfg["stream"].get("twitch") or {}).get("refresh"))


def _with_token(cfg, call):
    """call(cid, jeton d'acces, tw) avec le compte connecte ; jeton renouvele s'il a expire (4 h).
    Les reglages sont a enregistrer ensuite (le jeton de renouvellement a pu changer)."""
    with _LOCK:
        tw = cfg["stream"].get("twitch") or {}
        cid = client_id(cfg)
        if not cid or not tw.get("refresh"):
            raise TwitchError(tr("compte Twitch non connecté"))
        fresh = _ACCESS["refresh"] != tw["refresh"]
        token = _renew(cid, tw) if fresh else _ACCESS["token"]
        try:
            return call(cid, token, tw)
        except TwitchError as e:
            if e.status != 401 or fresh:
                raise
            return call(cid, _renew(cid, tw), tw)


def send_chat(cfg, channel, text):
    """0.22.1 : envoie text dans le tchat de channel ("" = sa propre chaine), avec le compte connecte."""
    res = _with_token(cfg, lambda cid, token, tw: _post_message(cid, token, tw, channel, text))
    if not res.get("is_sent"):
        raise TwitchError((res.get("drop_reason") or {}).get("message") or tr("message refusé par Twitch"))


def is_online(cfg, channel):
    """0.23.0 : cette chaine (la sienne ou une autre) est-elle en direct sur Twitch ?"""
    url = API_URL + "/streams?user_login=" + urllib.parse.quote(channel)
    data = _with_token(cfg, lambda cid, token, tw: _call(url, token=token, cid=cid)).get("data") or []
    return any(s.get("type") == "live" for s in data)


def _post_message(cid, token, tw, channel, text):
    to = tw["user_id"]
    if channel and channel != tw.get("login"):
        users = _call(API_URL + "/users?login=" + urllib.parse.quote(channel), token=token, cid=cid).get("data")
        if not users:
            raise TwitchError(tr("chaîne « %s » introuvable") % channel)
        to = users[0]["id"]
    q = urllib.parse.urlencode({"broadcaster_id": to, "sender_id": tw["user_id"]})
    data = _call(API_URL + "/chat/messages?" + q, token=token, cid=cid, js={"message": text}).get("data")
    return data[0] if data else {}


def refresh_key(cfg):
    """Avant le direct : relit la clé de stream avec le compte connecté et met à jour les réglages.
    -> (True, nom du compte) ; (False, None) si pas de compte, ou si la clé est celle d'une
    autre chaîne (keep_key, 0.22.3) ; TwitchError si Twitch refuse
    (le jeton de renouvellement est alors effacé quand il n'est plus valable : reconnexion)."""
    st = cfg["stream"]
    tw = st.get("twitch") or {}
    cid = client_id(cfg)
    if not tw.get("refresh") or not cid or tw.get("keep_key"):
        return False, None
    with _LOCK:
        token = _renew(cid, tw)
    acc = account(cid, token)
    tw.update({"user_id": acc["user_id"], "login": acc["login"], "name": acc["name"]})
    st["twitch"] = tw
    st["key"] = acc["key"]
    return True, acc["name"]
