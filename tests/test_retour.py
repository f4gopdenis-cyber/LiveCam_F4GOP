# -*- coding: utf-8 -*-
"""0.24.0 : retour Twitch a la place du S-metre (faux lecteur : aucune connexion a Twitch)."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")

try:
    from PySide6.QtWidgets import QApplication, QMessageBox
except ImportError:
    print("PySide6 absent : partie fenetre ignoree\nRETOUR OK")
    sys.exit(0)

from stationlive import cat, config, retour, webview

CALLS = []


class FakeView:
    def __init__(self, hwnd, data, host, folder, page, size, on_message, on_error, on_link):
        self.html = open(os.path.join(folder, page), encoding="utf-8").read()
        self.size, self.on_message, self.on_error = size, on_message, on_error
        CALLS.append(self)
        self.closed = False

    def resize(self, w, h):
        self.size = (w, h)

    hidden = 0

    def set_visible(self, on):
        self.hidden += not on

    def set_parent(self, hwnd):
        assert hwnd

    def close(self):
        self.closed = True


def main():
    app = QApplication(sys.argv)
    from stationlive.ui import MainWindow
    MainWindow.offer_ffmpeg = lambda self: None
    asked, opened = [], []
    QMessageBox.information = staticmethod(lambda *a: asked.append(a[2]))
    retour.open_browser = opened.append
    webview.WebView = FakeView
    cfg = config.load_config()
    cfg.update(demo_rigs=True, check_updates=False, active_cameras=[0], scene="camera")
    cfg["cameras"][0]["source"] = "test"
    cfg["screen"]["enabled"] = False
    cfg["weather"]["enabled"] = False
    win = MainWindow(cfg, cat.Journal())
    win.tchat.start = lambda channel: None               # pas de connexion au tchat
    win.resize(1366, 1000)
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def meter_shown():
        return win.player is None and win.rig_panel.show_meter and win.controls.panel.width() == 366 \
            and win.meter_btn.isChecked() and not win.retour_btn.isChecked()

    wait(1.5)
    assert meter_shown()

    print("1. pas de chaine, puis pas de WebView2 (Windows 7, Linux) : navigateur")
    win.retour_btn.click()
    assert asked and meter_shown() and not CALLS
    cfg["chat"]["channel"] = "radio_club_f6kbr"
    webview.version = lambda: ""
    win.retour_btn.click()
    assert opened == ["radio_club_f6kbr"] and meter_shown() and not CALLS

    print("2. le lecteur prend la place du cadran")
    webview.version = lambda: "140.0"
    win.retour_btn.click()
    wait(0.5)
    view = CALLS[-1]
    assert '{channel: "radio_club_f6kbr", parent: [location.hostname], width: "100%"' in view.html
    assert "muted: true" in view.html and "%%" not in view.html
    assert win.player_win is None and win.retour_btn.isChecked() and not win.meter_btn.isChecked()
    assert win.player.width() >= 400 and win.player.height() >= 300 and view.size[0] >= 400 and view.size[1] >= 300
    assert win.player.isVisible() and win.rig_panel.isVisible() and not win.controls.scrolling()
    if SHOTS:
        win.grab().save(os.path.join(SHOTS, "1_retour.png"))
    win.retour_btn.click()                               # deuxieme clic : rien ne change
    assert len(CALLS) == 1 and win.retour_btn.isChecked()

    print("2b. echange : le retour en grand, la camera en petit ; un clic sur la camera les remet")
    from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    def in_column(w):
        return win.controls.panel.isAncestorOf(w)

    def click(w):
        for kind, held in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
            pos = QPointF(w.rect().center())
            QApplication.sendEvent(w, QMouseEvent(kind, pos, QPointF(w.mapToGlobal(QPoint(5, 5))), Qt.LeftButton, held,
                                                  Qt.NoModifier))
        wait(0.4)

    big = win.preview.size()
    order = [win.left.itemAt(i).widget() for i in range(win.left.count())]
    zoom = str(cfg["cameras"][0].get("zoom"))
    assert win.swap_btn.isVisible()
    win.swap_btn.click()
    wait(0.5)
    if SHOTS:
        win.grab().save(os.path.join(SHOTS, "2_echange.png"))
    assert not view.hidden, "Twitch mettrait la lecture en pause"
    assert win.swapped and in_column(win.preview) and not in_column(win.player)
    assert win.player.width() > 700 and view.size[0] > 700 and not view.closed and len(CALLS) == 1
    assert win.preview.isVisible() and win.preview.pixmap().width() >= 400 and not win.controls.scrolling()
    click(win.preview)
    assert not win.swapped and in_column(win.player) and win.preview.size() == big
    assert order == [win.left.itemAt(i).widget() for i in range(win.left.count())]
    assert str(cfg["cameras"][0].get("zoom")) == zoom and win.left.stretch(win.left.indexOf(win.preview)) == 1
    win.swap_btn.click()                                 # S-metre pendant l'echange : tout revient en place

    print("3. S-metre : le lecteur est arrete")
    win.meter_btn.click()
    wait(0.3)
    assert view.closed and meter_shown() and win.rig_panel.meter_h == 150
    assert not win.swapped and not in_column(win.preview) and win.preview.size().height() == big.height()
    assert not win.swap_btn.isVisible() and win.preview.minimumWidth() == 320

    print("4. petit ecran : fenetre a part, la fermer remet les boutons")
    win.resize(1280, 632)
    wait(0.5)
    win.retour_btn.click()
    wait(0.5)
    assert win.player_win and win.player_win.isVisible() and win.rig_panel.show_meter
    assert win.controls.panel.width() == 366 and not win.controls.scrolling()
    assert win.player.width() >= 400 and win.player.height() >= 300
    win.swap_btn.click()                                 # la camera va dans la petite fenetre
    wait(0.4)
    if SHOTS:
        win.grab().save(os.path.join(SHOTS, "3_echange_portable.png"))
    assert win.player_win.isAncestorOf(win.preview) and not win.player_win.isAncestorOf(win.player)
    assert win.player.isVisible() and win.player.height() >= 300 and win.height() == 632
    win.player_win.close()
    wait(0.3)
    assert CALLS[-1].closed and meter_shown() and win.preview.isVisible() and win.left.indexOf(win.preview) >= 0

    print("5. erreur du lecteur, changement de chaine")
    win.resize(1366, 1000)
    wait(0.5)
    win.retour_btn.click()
    CALLS[-1].on_message('{"etat": "lecture"}')
    CALLS[-1].on_message("pas du json")
    CALLS[-1].on_message('{"etat": "injoignable"}')
    wait(0.3)
    assert CALLS[-1].closed and meter_shown()
    assert "Twitch ne répond pas" in win.log.toPlainText() and "lecture en cours" in win.log.toPlainText()
    win.retour_btn.click()
    cfg["chat"]["channel"] = "autre"
    win.reload_controls()
    wait(0.3)
    assert CALLS[-1].closed and meter_shown()

    print("6. quitter ferme le lecteur")
    win.retour_btn.click()
    win._quit_sans_question = True
    win.close()
    assert CALLS[-1].closed
    print("RETOUR OK")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
