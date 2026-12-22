# -*- coding: utf-8 -*-
"""0.19.4 : la fenetre principale peut etre reduite ; les commandes defilent."""
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")

try:
    from PySide6.QtCore import QPoint, QPointF, QRect, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
except ImportError:
    print("PySide6 absent : partie fenetre ignoree\nTAILLE FENETRE OK")
    sys.exit(0)

from stationlive import cat, config


def main():
    app = QApplication(sys.argv)
    from stationlive.ui import MainWindow
    MainWindow.offer_ffmpeg = lambda self: None          # sous Windows sans FFmpeg : pas de question
    cfg = config.load_config()
    cfg["demo_rigs"] = True
    cfg["check_updates"] = False
    cfg["cameras"][0]["source"] = "test"
    cfg["active_cameras"] = [0]
    cfg["screen"]["enabled"] = False
    cfg["scene"] = "camera"
    cfg["weather"]["enabled"] = False
    if SHOTS:
        cfg["appearance"] = {"theme": os.environ.get("LIVECAM_THEME", "")}
    win = MainWindow(cfg, cat.Journal())
    win.start_size()
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def shot(name):
        if SHOTS:
            win.grab().save(os.path.join(SHOTS, name))

    def wheel(widget):
        pos = QPointF(widget.rect().center())
        ev = QWheelEvent(pos, QPointF(widget.mapToGlobal(pos.toPoint())), QPoint(), QPoint(0, 120),
                         Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(widget, ev)

    wait(3)
    area = win.controls
    gain = win.audio_widgets[0][3]

    # fenetre haute : tout est visible, pas de barre, la molette regle le volume comme avant
    win.resize(1280, 1100)
    wait(0.5)
    shot("1_grande.png")
    assert not area.scrolling() and area.width() == area.panel.width() == 366
    v = gain.value()
    wheel(gain)
    assert gain.value() > v

    # fenetre reduite au minimum
    win.resize(100, 100)
    wait(0.5)
    shot("2_minimum.png")
    print("taille minimale : %d x %d" % (win.width(), win.height()))
    assert win.width() <= 760 and win.height() <= 360
    assert area.scrolling() and area.width() > 366
    pix = win.preview.pixmap()
    assert pix.width() <= win.preview.width() and pix.height() <= win.preview.height()

    # la molette ne change pas le volume quand la colonne defile
    v = gain.value()
    wheel(gain)
    assert gain.value() == v

    # le bouton du direct reste accessible en bas de la colonne
    area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    wait(0.2)
    shot("3_minimum_bas.png")
    y = win.live_btn.mapTo(area.viewport(), QPoint(0, 0)).y()
    assert 0 <= y and y + win.live_btn.height() <= area.viewport().height()

    # l'etat du direct, plus long, n'elargit pas la fenetre
    win.t_info.stop()
    win.warning.setText("Le PC ou la connexion ne suit pas (vitesse < 1). Baissez la résolution, les images/s "
                        "ou le débit dans Réglages.")
    win.warning.setMinimumHeight(win.warning.heightForWidth(win.warning.width()))
    win.status.setText("EN DIRECT  00:12:34  |  4500 kbps  |  30 i/s  |  vitesse 1.00x  |  NVIDIA NVENC (carte graphique)")
    wait(0.3)
    assert win.minimumSizeHint().width() <= 760
    shot("4_direct.png")
    assert win.preview.geometry().bottom() < win.status.geometry().top()
    assert win.status.geometry().bottom() < win.warning.geometry().top()
    assert win.warning.geometry().bottom() < win.bottom.geometry().top()
    win.warning.setText("")
    win.t_info.start(250)

    # 0.20.2 : PC portable 1920 x 1080 agrandi a 150 % : tout est visible sans defiler
    for w, h in ((1280, 632), (1366, 690), (1536, 784)):
        win.resize(w, h)
        wait(0.5)
        shot("6_portable_%dx%d.png" % (w, h))
        print("%d x %d : cadran %d" % (w, h, win.rig_panel.meter_h))
        assert win.compact and not area.scrolling(), "la colonne defile en %d x %d" % (w, h)
        for b in [win.live_btn, win.settings_btn, win.guide_btn, win.qsl_btn] + [x for r in win.audio_widgets for x in r]:
            p = b.mapTo(win, QPoint(0, 0))
            assert b.isVisible() and win.rect().contains(QRect(p, b.size())), b
    win.reload_controls()                               # reglages changes : la disposition reste
    wait(0.5)
    assert win.compact and not area.scrolling() and win.live_btn.isVisible()

    # retour a une grande fenetre : disposition normale
    win.resize(1280, 1100)
    wait(0.5)
    assert not win.compact and not area.scrolling() and win.rig_panel.meter_h == 150
    assert win.controls.panel.isAncestorOf(win.live_btn) and win.dual_label.isVisible()

    win.resize(900, 600)
    wait(0.5)
    shot("5_moyenne.png")
    win._quit_sans_question = True
    win.close()
    print("TAILLE FENETRE OK")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
