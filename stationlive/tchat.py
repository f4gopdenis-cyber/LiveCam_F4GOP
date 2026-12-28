# -*- coding: utf-8 -*-
"""0.22.0 : tchat Twitch. Lecture seule, sans compte ni mot de passe : Twitch laisse n'importe qui lire
un tchat avec un nom « justinfan » suivi de chiffres. LiveCam n'ecrit jamais dans le tchat.
Un message choisi dans la fenetre principale est garde ici le temps de son affichage sur la video.
Ce module n'utilise pas Qt."""
import collections
import random
import re
import socket
import threading
import time

from . import netssl
from .i18n import tr

HOST, PORT = "irc.chat.twitch.tv", 6697
MAX_MESSAGES = 200
SILENCE = 60               # sans rien recevoir pendant ce temps, on demande a Twitch s'il est encore la
JOIN_WAIT = 15             # une chaine qui n'existe pas ne repond rien
OWN_COLOR = "#3DDC97"      # pseudo des messages ecrits dans LiveCam (login vide)
_CHANNEL_RX = re.compile(r"^[a-z0-9_]{1,25}$")
_COLOR_RX = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ESC = {"\\s": " ", "\\:": ";", "\\\\": "\\", "\\r": " ", "\\n": " "}


def channel_name(text):
    """« https://www.twitch.tv/F4GOP », « #f4gop » ou « F4GOP » -> « f4gop » ; "" si ce n'est pas un nom."""
    t = (text or "").strip().lower()
    t = re.sub(r"^(https?://)?((www|m)\.)?twitch\.tv/(popout/)?", "", t)
    t = re.split(r"[/?#]", t.lstrip("#@"))[0]
    return t if _CHANNEL_RX.match(t) else ""


def _unescape(v):
    return re.sub(r"\\(.|$)", lambda m: _ESC.get(m.group(0), m.group(1)), v)


def parse(line):
    """Ligne IRC -> (etiquettes, expediteur, commande, parametres)."""
    tags, prefix = {}, ""
    if line.startswith("@"):
        raw, _, line = line[1:].partition(" ")
        for t in raw.split(";"):
            k, _, v = t.partition("=")
            tags[k] = _unescape(v)
    line = line.lstrip(" ")
    if line.startswith(":"):
        prefix, _, line = line[1:].partition(" ")
    head, sep, last = line.partition(" :")
    params = head.split()
    cmd = params.pop(0).upper() if params else ""
    if sep:
        params.append(last)
    return tags, prefix.split("!")[0], cmd, params


class Message:
    __slots__ = ("id", "login", "name", "color", "text", "time")

    def __init__(self, mid, login, name, color, text, when):
        self.id, self.login, self.name, self.color, self.text, self.time = mid, login, name, color, text, when


class Chat:
    """Tchat d'une chaine, lu dans un fil a part. L'etat se lit avec snapshot() depuis la fenetre."""

    def __init__(self, journal=None):
        self.journal = journal
        self.lock = threading.Lock()
        self.messages = collections.deque(maxlen=MAX_MESSAGES)
        self.version = 0                   # change a chaque nouveau message, retrait ou changement d'etat
        self.channel = ""
        self.state = "off"                 # off | connecting | on | silent (chaine sans reponse) | lost
        self._stop = None
        self._shown = None                 # (Message, heure de fin ou None)
        self._n = 0
        self._echo = []                    # (compte, texte, heure) envoyes a Twitch, qui vont revenir par le tchat

    # ------------------------------------------------------------ marche / arret
    def start(self, channel):
        """Lit le tchat de cette chaine ("" = arret). Ne fait rien si elle est deja lue."""
        channel = channel_name(channel)
        if channel == self.channel:
            return
        self.stop()
        if not channel:
            return
        stop = threading.Event()
        with self.lock:
            self.channel, self._stop, self.state = channel, stop, "connecting"
            self.version += 1
        threading.Thread(target=self._run, args=(channel, stop), daemon=True).start()

    def stop(self):
        with self.lock:
            if self._stop is not None:
                self._stop.set()
            self._stop, self.channel, self.state, self._shown = None, "", "off", None
            self.messages.clear()
            self.version += 1

    # ------------------------------------------------------------ message sur la video
    def show(self, msg, seconds=0):
        """Met ce message sur la video ; seconds = 0 : jusqu'a ce qu'il soit retire."""
        with self.lock:
            self._shown = (msg, time.monotonic() + seconds if seconds else None)

    def add_own(self, name, text):
        """0.22.1 : message ecrit dans LiveCam, pour la video (l'envoi a Twitch se fait a part)."""
        with self.lock:
            self._n += 1
            msg = Message("moi-%d" % self._n, "", name, OWN_COLOR, text, time.time())
            self.messages.append(msg)
            self.version += 1
        return msg

    def expect(self, login, text):
        """0.22.1 : ce message part vers Twitch : ne pas l'afficher une 2e fois quand il reviendra."""
        with self.lock:
            self._echo.append((login, text, time.monotonic()))

    def _is_echo(self, login, text):
        self._echo = [e for e in self._echo if time.monotonic() - e[2] < 30]
        for e in self._echo:
            if e[:2] == (login, text):
                self._echo.remove(e)
                return True
        return False

    def hide(self):
        with self.lock:
            self._shown = None

    def shown(self):
        """Message a montrer maintenant sur la video, ou None."""
        with self.lock:
            if self._shown and self._shown[1] is not None and time.monotonic() >= self._shown[1]:
                self._shown = None
            return self._shown[0] if self._shown else None

    def snapshot(self):
        with self.lock:
            return self.version, self.state, list(self.messages)

    # ------------------------------------------------------------ connexion
    def _connect(self):
        s = socket.create_connection((HOST, PORT), timeout=10)
        try:
            return netssl.context().wrap_socket(s, server_hostname=HOST)
        except Exception:
            s.close()
            raise

    def _set_state(self, stop, state):
        with self.lock:
            if self._stop is stop and self.state != state:
                self.state = state
                self.version += 1

    def _log(self, text):
        if self.journal is not None:
            self.journal.write(text)

    def _run(self, channel, stop):
        wait, told = 2, False
        while not stop.is_set():
            joined, why = False, ""
            try:
                joined = self._session(channel, stop)
            except Exception as e:              # reseau coupe, Twitch en panne... : on recommence
                why = netssl.explain(e)
                with self.lock:
                    joined = self._stop is stop and self.state == "on"
            if stop.is_set():
                return
            if joined:
                wait, told = 2, False
            self._set_state(stop, "lost")
            if why and not told:                # une seule ligne au journal par coupure
                told = True
                self._log(tr("Tchat Twitch : connexion perdue (%s), nouvel essai automatique") % why)
            stop.wait(wait)
            wait = min(60, wait * 2)

    def _session(self, channel, stop):
        """Une connexion, jusqu'a sa coupure -> True si le tchat a ete rejoint."""
        sock = self._connect()
        joined = False
        try:
            def send(t):
                sock.sendall((t + "\r\n").encode("utf-8"))
            send("CAP REQ :twitch.tv/tags twitch.tv/commands")
            send("NICK justinfan%d" % random.randint(10000, 99999))
            send("JOIN #" + channel)
            sock.settimeout(1.0)
            buf, begin = b"", time.monotonic()
            last, asked = begin, False
            while not stop.is_set():
                try:
                    data = sock.recv(8192)
                    if not data:
                        return joined
                    buf += data
                    last, asked = time.monotonic(), False
                except socket.timeout:
                    pass
                now = time.monotonic()
                if now - last > SILENCE + 15:
                    return joined
                if now - last > SILENCE and not asked:
                    asked = True
                    send("PING :livecam")
                if not joined and now - begin > JOIN_WAIT:
                    self._set_state(stop, "silent")
                *lines, buf = buf.split(b"\n")
                for raw in lines:
                    tags, login, cmd, params = parse(raw.decode("utf-8", "replace").rstrip("\r"))
                    if cmd == "PING":
                        send("PONG :" + (params[-1] if params else ""))
                    elif cmd == "RECONNECT":         # Twitch va couper ce serveur
                        return joined
                    elif cmd == "ROOMSTATE" and not joined:
                        joined = True
                        self._set_state(stop, "on")
                        self._log(tr("Tchat Twitch : lecture du tchat de %s") % channel)
                    else:
                        self._handle(stop, tags, login, cmd, params)
            return joined
        finally:
            sock.close()

    def _handle(self, stop, tags, login, cmd, params):
        with self.lock:
            if self._stop is not stop:               # la chaine a change entre-temps
                return
            if cmd == "PRIVMSG" and len(params) >= 2:
                text = params[-1]
                if text.startswith("\x01ACTION"):    # /me
                    text = text[7:]
                text = "".join(c if c.isprintable() or c == "\u200d" else " " for c in text).strip()
                if not text or self._is_echo(login, text):
                    return
                self._n += 1
                color = tags.get("color", "")
                self.messages.append(Message(tags.get("id") or "local-%d" % self._n, login,
                                             tags.get("display-name") or login,
                                             color if _COLOR_RX.match(color) else "", text, time.time()))
            elif cmd == "CLEARMSG":                  # un message efface par un moderateur
                self._drop(lambda m: m.id == tags.get("target-msg-id"))
            elif cmd == "CLEARCHAT":                 # spectateur exclu, ou tout le tchat efface
                who = params[1] if len(params) > 1 else None
                self._drop(lambda m: who is None or m.login == who)
            else:
                return
            self.version += 1

    def _drop(self, bad):
        """Retire ces messages de la liste, et de la video si l'un d'eux y est (verrou deja pris).
        Ceux ecrits dans LiveCam ne sont pas sur Twitch : ils restent."""
        def gone(m):
            return m.login and bad(m)
        keep = [m for m in self.messages if not gone(m)]
        self.messages.clear()
        self.messages.extend(keep)
        if self._shown and gone(self._shown[0]):
            self._shown = None
