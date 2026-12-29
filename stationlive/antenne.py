# -*- coding: utf-8 -*-
"""0.23.0 : retour de la chaine Twitch pendant le direct : la video y est-elle vraiment ?

LiveCam peut croire qu'il diffuse alors que la chaine est coupee. Un fil demande donc a Twitch, avec le
compte connecte (n'importe lequel : pas besoin d'etre proprietaire de la chaine), si elle est en ligne.
Twitch repond avec une ou deux minutes de retard : d'ou le delai GRACE apres un depart ou une reprise.
Ce module n'utilise pas Qt."""
import threading
import time

from . import netssl, twitch
from .i18n import tr

POLL = 15                  # secondes entre deux questions a Twitch
GRACE = 180                # temps laisse a Twitch pour voir arriver la video
CONFIRM = 2                # reponses « hors ligne » de suite avant de prevenir


def watched_channel(cfg):
    """Chaine du direct : celle du compte si la cle est la sienne, sinon (radio-club...) celle du tchat."""
    tw = cfg["stream"].get("twitch") or {}
    if not tw.get("keep_key") and tw.get("login"):
        return tw["login"]
    return cfg["chat"].get("channel", "")


class Watch:
    """state : off | wait (pas encore vue) | on | cut (coupee) | never (jamais vue en ligne)
    | account (pas de compte connecte) | unknown (Twitch ne repond pas)."""

    def __init__(self, journal=None):
        self.journal = journal
        self.channel, self.state = "", "off"
        self.save = False                  # le jeton de renouvellement a change : reglages a enregistrer
        self._stop = None
        self._since = 0.0
        self._seen, self._missing = False, 0

    def start(self, cfg):
        self.stop()
        self.channel = watched_channel(cfg)
        if not self.channel:
            return
        self._seen = False
        self.grace()
        self.state = "wait" if twitch.can_send(cfg) else "account"
        if self.state == "account":
            return
        self._stop = threading.Event()
        threading.Thread(target=self._run, args=(cfg, self.channel, self._stop), daemon=True).start()

    def stop(self):
        if self._stop is not None:
            self._stop.set()
        self._stop, self.state = None, "off"

    def grace(self):
        """Depart ou reprise de l'envoi : Twitch a de nouveau GRACE secondes pour voir la video."""
        self._since, self._missing = time.monotonic(), 0
        if self.state in ("cut", "never"):
            self.state = "wait"

    def _run(self, cfg, channel, stop):
        told = False
        while not stop.is_set():
            tw = cfg["stream"]["twitch"]
            token = tw.get("refresh")
            online = None
            try:
                online = twitch.is_online(cfg, channel)
                told = False
            except Exception as e:             # Twitch ou Internet ne repond pas : on ne sait pas
                if not told and not stop.is_set() and self.journal is not None:
                    self.journal.write(tr("Retour de la chaîne %s impossible : %s") % (
                        channel, getattr(e, "message", None) or netssl.explain(e)))
                told = True
            if tw.get("refresh") != token:
                self.save = True
            if stop.is_set():
                return
            self._answer(online, bool(tw.get("refresh")))
            if self.state == "account":
                return
            stop.wait(POLL)

    def _answer(self, online, account=True):
        old = self.state
        if online:
            self._seen, self._missing, self.state = True, 0, "on"
        elif online is None:
            # une coupure deja annoncee reste affichee
            if not account:
                self.state = "account"
            elif old not in ("cut", "never"):
                self.state = "unknown"
        else:
            self._missing += 1
            if time.monotonic() - self._since < GRACE:
                self.state = "wait"
            elif self._missing >= CONFIRM:
                self.state = "cut" if self._seen else "never"
        if self.journal is None or self.state == old:
            return
        if self.state == "on":
            self.journal.write(tr("Twitch : la chaîne %s est en ligne") % self.channel)
        elif self.state == "cut":
            self.journal.write(tr("Twitch : la vidéo est coupée sur la chaîne %s") % self.channel)
        elif self.state == "never":
            self.journal.write(tr("La chaîne %s n'est pas en ligne sur Twitch : vérifiez la clé de stream et le nom "
                                  "de la chaîne dans Réglages > Twitch.") % self.channel)
