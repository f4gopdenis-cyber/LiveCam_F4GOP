# -*- coding: utf-8 -*-
"""0.24.0 : retour du direct, tel que les spectateurs le voient, avec le lecteur officiel de Twitch.
Twitch demande son lecteur, en 400 x 300 au moins, et rien par-dessus (dev.twitch.tv/docs/embed)."""
import json
import os

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from . import webview
from .config import config_path
from .i18n import tr

MIN_W, MIN_H = 400, 300
HOST = "livecam.example"            # adresse interne a LiveCam (« .example » n'existe pas sur Internet)
PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
html, body, #lecteur { margin:0; width:100%%; height:100%%; background:#000; overflow:hidden; }
</style></head><body><div id="lecteur"></div><script>
function dire(e, plus) { window.chrome.webview.postMessage(JSON.stringify(Object.assign({etat: e}, plus || {}))); }
var s = document.createElement("script");
s.src = "https://player.twitch.tv/js/embed/v1.js";
s.onerror = function () { dire("injoignable"); };
s.onload = function () {
  var P = Twitch.Player;
  var p = new P("lecteur", {channel: %s, parent: [location.hostname], width: "100%%", height: "100%%",
                            autoplay: true, muted: true});
  p.addEventListener(P.READY, function () { dire("pret"); });
  p.addEventListener(P.PLAYING, function () { dire("lecture"); });
  p.addEventListener(P.ONLINE, function () { dire("en_ligne"); });
  p.addEventListener(P.OFFLINE, function () { dire("hors_ligne"); });
  p.addEventListener(P.PLAYBACK_BLOCKED, function () { dire("bloque"); });
  // Twitch met en pause un lecteur cache (fenetre reduite dans la barre des taches) : la lecture reprend
  var lisait = false, essais = [];
  function reprendre() { if (lisait && !document.hidden && p.isPaused()) p.play(); }
  document.addEventListener("visibilitychange", function () {
    essais.forEach(clearTimeout);
    essais = [];
    if (document.hidden) { lisait = lisait || !p.isPaused(); return; }
    dire("visible", {lisait: lisait});
    essais = [500, 1500, 3000].map(function (ms) { return setTimeout(reprendre, ms); });
    essais.push(setTimeout(function () { lisait = false; }, 3500));
  });
  setInterval(function () {
    var v = p.getPlaybackStats ? p.getPlaybackStats() : {};
    dire("mesures", {retard: v.hlsLatencyBroadcaster, image: v.videoResolution, debit: v.playbackRate, pause: p.isPaused()});
  }, 5000);
};
document.head.appendChild(s);
</script></body></html>
"""


def available():
    return bool(webview.version())


def channel_url(channel):
    return "https://www.twitch.tv/" + channel


def open_browser(channel):
    QDesktopServices.openUrl(QUrl(channel_url(channel)))


class Player(QWidget):
    """Lecteur de Twitch dans LiveCam. on_state(etat, infos) suit la lecture."""
    view = None
    moving = False                  # change de place dans LiveCam : la lecture continue

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(MIN_W, MIN_H)
        self.setAttribute(Qt.WA_DontCreateNativeAncestors)
        self.setAttribute(Qt.WA_NativeWindow)
        self.setStyleSheet("background:#000;")
        self.setAttribute(Qt.WA_StyledBackground)
        self.channel = ""
        self.on_state = lambda state, info: None

    def _pixels(self):
        k = self.devicePixelRatioF()
        return round(self.width() * k), round(self.height() * k)

    def start(self, channel):
        self.stop()
        self.channel = channel
        base = os.path.join(os.path.dirname(config_path()), "retour_twitch")
        folder = os.path.join(base, "page")
        try:
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
                f.write(PAGE % json.dumps(channel))
            self.view = webview.WebView(int(self.winId()), os.path.join(base, "donnees"), HOST, folder, "index.html",
                                        self._pixels(), self._message, self._error,
                                        lambda url: QDesktopServices.openUrl(QUrl(url)))
        except (OSError, webview.WebViewError) as e:
            self._error(str(e))

    def stop(self):
        if self.view:
            self.view.close()
            self.view = None

    def _message(self, text):
        try:
            info = json.loads(text)
            state = info.pop("etat")
        except (ValueError, KeyError, AttributeError):
            return
        self.on_state(state, info)

    def _error(self, text):
        self.view = None
        self.on_state("erreur", {"texte": text})

    def event(self, ev):
        if ev.type() == QEvent.WinIdChange and self.view and self.internalWinId():            # Qt a refait la fenetre en la deplacant
            self.view.set_parent(int(self.winId()))
        return super().event(ev)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self.view:
            self.view.resize(*self._pixels())

    def showEvent(self, ev):
        super().showEvent(ev)
        if self.view and not self.moving:
            self.view.set_visible(True)

    def hideEvent(self, ev):
        super().hideEvent(ev)
        if self.view and not self.moving:
            self.view.set_visible(False)


class PlayerWindow(QDialog):
    """Petit ecran : le lecteur ne tient pas dans la colonne, il a sa propre fenetre."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Retour Twitch"))
        self.setWindowFlag(Qt.WindowMinMaxButtonsHint, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.lay = lay
        self.on_close = lambda: None
        self.resize(640, 360)

    def closeEvent(self, ev):
        super().closeEvent(ev)
        self.on_close()

    def reject(self):                                    # touche Echap
        self.close()
