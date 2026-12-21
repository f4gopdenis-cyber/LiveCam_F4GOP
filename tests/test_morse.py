"""0.19.0 : decodeur morse (CW) : le son d'un poste est decode en texte, affiche dans une fenetre
et (bouton CW) sur la video, place et agrandi a la souris."""
import os
import sys
import tempfile
import time

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")          # dossier ou ranger des captures (apercu pour denis)

from stationlive import morse  # noqa: E402

MSG = "CQ CQ DE F4GOP F4GOP PSE K 5NN TU 73"


def decode(snd, dec=None, chunk=960):
    dec = dec or morse.MorseDecoder()
    # 1 s de silence a la fin : le squelch laisse passer les lettres ~0,5 s apres les avoir entendues
    snd = np.concatenate([snd, np.zeros(48000, np.float32)])
    for i in range(0, len(snd), chunk):
        dec.feed(snd[i:i + chunk])
    return dec


def decoder_tests():
    rng = np.random.default_rng(7)
    ok = total = 0
    for wpm in (12, 18, 25, 32, 40):
        for noise in (0.0, 0.05, 0.15):
            for freq in (550, 800, 1100):
                snd = np.concatenate([np.zeros(24000, np.float32), morse.encode(MSG, wpm, freq, amp=0.3),
                                      np.zeros(24000, np.float32)])
                snd = (snd + rng.normal(0, noise, len(snd))).astype(np.float32)
                d = decode(snd)
                out = d.tail(200).strip()
                total += 1
                ok += out == MSG
                # la note et la vitesse sont trouvees toutes seules
                assert abs(d.freq - freq) < 15, (wpm, noise, freq, d.freq)
                assert abs(d.wpm - wpm) < wpm * 0.15, (wpm, noise, freq, d.wpm)
                # au pire la 1re lettre est ratee
                assert out.endswith(MSG[3:]), (wpm, noise, freq, out)
    print("Décodage : %d messages parfaits sur %d" % (ok, total))
    assert ok >= total * 0.9
    # signal faible dans le bruit de bande (filtre CW 500 Hz) : +3 dB, lisible a l'oreille
    import difflib
    txt = "CQ CQ DE F4GOP F4GOP PSE K UR RST 579 579 NAME DENIS QTH FLERS 73 TU"
    n0 = 48000 * 2
    sig = np.concatenate([np.zeros(n0), morse.encode(txt, 20, 700, amp=1.0), np.zeros(48000)])
    X = np.fft.rfft(rng.normal(0, 1, len(sig)))
    f = np.fft.rfftfreq(len(sig), 1 / 48000)
    X[(f < 450) | (f > 950)] = 0
    nz = np.fft.irfft(X, len(sig))
    nz = nz / np.std(nz) * 0.05
    x = (sig * 0.05 * np.sqrt(2) * 10 ** (3 / 20) + nz).astype(np.float32)
    out = " ".join(decode(x).tail(300).split())
    ratio = difflib.SequenceMatcher(None, out, txt).ratio()
    print("Signal faible (+3 dB dans 500 Hz) : %.0f %% juste" % (100 * ratio))
    assert ratio > 0.8, out
    # manipulation lourde ou a la main : les espaces sont appris (pas de « G 0GP H » ni de « DEG4 »)
    txt = "CQ CQ DE G0GPH G0GPH PSE K TNX FER CALL UR RST 599 OP PETER QTH TRYTE"
    for wt, jit in ((0.02, 0.0), (0.012, 0.25), (-0.012, 0.15)):
        snd = np.concatenate([np.zeros(24000, np.float32), morse.encode(txt, 22, 650, amp=.3, weight=wt,
                                                                        jitter=jit, seed=1)])
        out = " ".join(decode(snd).tail(300).split())
        assert out == txt, (wt, jit, out)
    # tous les caracteres : lettres, chiffres, ponctuation, accents, prosignes (<AR>, <SK>, <KN>...)
    for code, ch in morse.MORSE.items():
        for wpm in (18, 28):
            snd = np.concatenate([np.zeros(24000, np.float32),
                                  morse.encode("EE %s TT %s" % (ch, ch), wpm, 650, amp=.3)])
            out = decode(snd).tail(50).strip()
            assert out == "EE %s TT %s" % (ch, ch), (code, ch, wpm, out)
    fr = "ÇA VA ? OUI, TRÈS BIEN. ÉTÉ À FLERS : 73 ! QRZ? F4GOP/P = <AR> <SK>"
    out = decode(np.concatenate([np.zeros(24000, np.float32), morse.encode(fr, 22, 700, amp=.3)])).tail(200)
    assert out.strip() == fr, out
    # changement de vitesse, QSB et un 2e signal plus faible a cote
    a = np.concatenate([morse.encode("VVV DE F4GOP TEST", 15, 700, amp=.3),
                        morse.encode("QRQ NOW AT THIRTY WPM 73 SK", 30, 700, amp=.3)])
    t = np.arange(len(a)) / 48000
    other = morse.encode(" ".join(["EISH"] * 12), 22, 1000, amp=.08)
    other = np.pad(other, (0, max(0, len(a) - len(other))))[:len(a)]
    x = (a * (0.65 + 0.35 * np.sin(2 * np.pi * 0.3 * t)) + other + rng.normal(0, 0.05, len(a))).astype(np.float32)
    d = decode(np.concatenate([np.zeros(24000, np.float32), x, np.zeros(24000, np.float32)]))
    out = d.tail(200)
    assert "DE F4GOP TEST" in out and "NOW AT THIRTY WPM 73 SK" in out and abs(d.freq - 700) < 15, out
    # pas de texte avec du bruit seul : bruit blanc, puis bruit de bande filtre (CW 500 Hz) avec parasites
    d = decode(rng.normal(0, 0.1, 48000 * 5).astype(np.float32))
    assert len(d.tail(100).strip()) <= 2, repr(d.tail(100))
    n = 48000 * 20
    X = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / 48000)
    X[(f < 450) | (f > 950)] = 0
    y = np.fft.irfft(X, n)
    y = y / np.std(y) * 0.1
    for _ in range(60):                                       # parasites (QRN)
        i = rng.integers(0, n - 2000)
        y[i:i + rng.integers(100, 1500)] *= rng.uniform(2, 6)
    y *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.2 * np.arange(n) / 48000)
    d = decode(y.astype(np.float32))
    assert len(d.tail(500).replace(" ", "")) <= 2, repr(d.tail(500))
    # petits trous dans les traits (QSB rapide, AGC du poste) : M ne doit plus etre lu W
    txt = "MM MMM TEST M5M MMM DE F4GOP 73 M"
    for wpm in (15, 20):
        snd = np.concatenate([np.zeros(24000, np.float32), morse.encode(txt, wpm, 650, amp=.3),
                              np.zeros(24000, np.float32)])
        on = np.flatnonzero(np.abs(snd) > 0.05)
        for _ in range(40):
            i = on[rng.integers(len(on))]
            snd[i:i + int(rng.uniform(0.004, 0.010) * 48000)] *= 0.15
        snd = (snd + rng.normal(0, 0.05, len(snd))).astype(np.float32)
        out = decode(snd).tail(100).strip()
        assert out == txt, (wpm, out)
    # note fixe a la main : l'autre signal est ignore
    mix = np.concatenate([np.zeros(24000, np.float32), morse.encode("TEST", 20, 600, amp=.3)])
    mix = mix + np.pad(morse.encode("OOOO", 20, 1000, amp=.3), (0, len(mix)))[:len(mix)]
    d = decode(mix.astype(np.float32), morse.MorseDecoder(freq=600))
    assert d.tail(50).strip() == "TEST", d.tail(50)
    # mise en lignes de l'encadre video (les plus recentes en bas) ; extras a besoin de PySide6
    try:
        from stationlive import extras
    except ImportError:
        return
    r = extras.morse_rows("AAAA BBBB CCCC DDDD", 9, 2)
    assert r == ["AAAA BBBB", "CCCC DDDD"], r
    assert extras.morse_rows("AAAA BBBB CCCC DDDD E", 9, 2) == ["CCCC DDDD", "E"]
    assert extras.morse_rows("", 10, 2) == ["", ""]


def main():
    decoder_tests()
    try:
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : essai de la fenetre sauté" % e)
        print("MORSE OK")
        sys.stdout.flush()
        return
    os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
    app = QApplication.instance() or QApplication([])
    from stationlive import cat, config, extras

    # encadre video : largeur reglee, au-dessus du bandeau
    mc = dict(config.DEFAULT_CONFIG["images"]["morse"])
    img = extras.morse_image(mc, 800, "CQ CQ DE F4GOP", 22)
    assert abs(img.width() - 800) <= 2 and img.height() > 50
    p = extras.morse_patch(mc, 1920, 1080, 120, 1.0, "CQ", 20)
    assert p.x < 960 and p.y + p.src.shape[0] <= 1080 - 120

    if os.environ.get("LIVECAM_LANG"):              # captures du guide dans une autre langue
        from stationlive import i18n
        i18n.load(os.environ["LIVECAM_LANG"])
    from stationlive.ui import MainWindow, MorseWindow
    cfg = config.load_config()
    assert cfg["images"]["morse"]["enabled"] is False
    cfg["demo_rigs"] = True
    cfg["callsign"] = "F4GOP"
    cfg["cameras"][0]["source"] = "test"
    cfg["active_cameras"] = [0]
    cfg["screen"]["enabled"] = False
    cfg["scene"] = "camera"
    cfg["weather"]["enabled"] = False
    for ch in cfg["audio"]["channels"]:
        ch["device"] = ""
    for k in cfg["images"]:
        if isinstance(cfg["images"][k], dict):
            cfg["images"][k]["enabled"] = False
    win = MainWindow(cfg, cat.Journal())
    win.resize(1280, 760)
    win.show()

    def wait(sec):
        t0 = time.time()
        while time.time() - t0 < sec:
            app.processEvents()
            time.sleep(0.02)

    def shot(name, widget=None):
        if SHOTS:
            wait(0.4)
            (widget or win).grab().save(os.path.join(SHOTS, name))

    wait(3)
    pv = win.preview
    comp = win.station.compositor
    c = cfg["images"]["morse"]

    # bouton CW : texte sur la video + fenetre du decodeur
    win.extra_buttons["morse"].click()
    assert c["enabled"] and win.extra_buttons["morse"].isChecked()
    mw = win.morse_win
    assert isinstance(mw, MorseWindow) and mw.isVisible() and mw.show_video.isChecked()
    assert win.cw.listening
    wait(0.5)
    assert "morse" in comp.boxes()

    # le son du poste choisi arrive au decodeur (on remplace la carte son par un faux son morse)
    snd = morse.encode("TEST DE F4GOP", 25, 650, amp=0.3)
    snd = np.concatenate([np.zeros(9600, np.float32), snd])
    stereo = np.repeat(snd[:, None], 2, 1)
    ch = win.station.audio.channels[1]
    mw.channel.setCurrentIndex(1)
    assert c["channel"] == 1
    import threading

    def carte_son():                       # comme une vraie carte son : 480 echantillons toutes les 10 ms
        t0 = time.perf_counter()
        ch.push(np.zeros((2880, 2), np.float32))
        for i in range(0, len(stereo), 480):
            ch.push(stereo[i:i + 480])
            delay = t0 + (i + 480) / 48000 - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
    th = threading.Thread(target=carte_son)
    th.start()
    while th.is_alive():
        wait(0.1)
    wait(1)
    assert "TEST DE F4GOP" in win.cw.tail(100), repr(win.cw.tail(100))

    # bouton Essai : CQ de l'indicatif, a vitesse reelle, montre dans la fenetre et sur la video
    mw.clear()
    mw.b_test.click()
    t0 = time.time()
    peaks = []
    while "K" not in win.cw.tail(100).split("F4GOP")[-1] and time.time() - t0 < 20:
        wait(0.2)
        sp = win.cw.spectrum
        if sp is not None:
            peaks.append(sp[0][int(np.argmax(sp[1]))])
    wait(0.6)
    assert "CQ CQ DE F4GOP F4GOP K" in mw.text.toPlainText(), repr(mw.text.toPlainText())
    assert "CQ" in comp.morse_key[1]
    # petit spectre : la note du signal y est ; clic = note fixe, double-clic = automatique
    assert peaks and abs(float(np.median(peaks)) - 650) < 10, peaks
    from PySide6.QtCore import QPointF as _P
    x = (650 - 300) / 1200 * mw.spectrum.width()
    pt = _P(x + 6, 20)
    mw.spectrum.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, pt, mw.spectrum.mapToGlobal(pt),
                                            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert not mw.auto.isChecked() and abs(win.cw.fixed_freq - 650) < 6 and abs(c["freq"] - 650) < 6, c["freq"]
    mw.spectrum.mouseDoubleClickEvent(None)
    assert mw.auto.isChecked() and win.cw.fixed_freq is None and c["freq"] == 0
    # filtre etroit / large
    mw.filter.setCurrentIndex(mw.filter.findData("etroit"))
    assert win.cw.win == morse.FILTERS["etroit"] and c["filter"] == "etroit"
    mw.filter.setCurrentIndex(mw.filter.findData("moyen"))
    shot("2_fenetre_decodeur.png", mw)
    mw.video_dlg.show()
    wait(0.3)
    shot("4_reglages_affichage.png", mw.video_dlg)
    mw.video_dlg.close()
    shot("1_morse_sur_la_video.png")
    mw.show_spec.setChecked(True)                   # option : le spectre aussi sur la video
    wait(0.6)
    assert c["spectrum"] and comp.boxes()["morse"][3] > 30
    shot("1b_spectre_sur_la_video.png")
    mw.panel.setChecked(True)                       # option : la fenetre du decodeur sur la video
    wait(0.6)
    assert c["panel"] and not mw.full.isEnabled()
    wait(0.6)
    assert win.cw.panel_img is not None and not win.cw.panel_img.isNull()
    b = comp.boxes()["morse"]
    assert b[2] < win.station.W * 0.7 and abs(b[3] / b[2] - mw.height() / mw.width()) < 0.05, b
    shot("1c_fenetre_sur_la_video.png")
    mw.close()                                      # fenetre fermee : elle reste sur la video
    wait(0.8)
    assert "morse" in comp.boxes() and comp.morse_key[0] == "panel"
    # fenetre cachee : un texte de quelques lignes reste affiche en entier (il ne « part » plus)
    with win.cw.lock:
        win.cw.text.extend("CQ IT9VDQ IT9VDQ 5NN TU " * 8)
        win.cw.total += 1
    mw.refresh()
    assert mw.text.verticalScrollBar().value() == 0, mw.text.verticalScrollBar().value()
    win.clear_morse_text()                           # clic droit « Effacer le texte décodé »
    assert not win.cw.tail(100) and not mw.text.toPlainText()
    # les commandes de la fenetre incrustee marchent directement sur l'apercu
    from PySide6.QtGui import QMouseEvent as _ME

    def on_pv(widget, fx=0.5, fy=0.5):
        r = pv.box_on_screen("morse")
        wp = widget.mapTo(mw, _P(widget.width() * fx, widget.height() * fy).toPoint())
        return _P(r[0] + wp.x() / mw.width() * r[2], r[1] + wp.y() / mw.height() * r[3])

    def press(pt):
        pv.mousePressEvent(_ME(_ME.MouseButtonPress, pt, pv.mapToGlobal(pt), Qt.LeftButton,
                               Qt.LeftButton, Qt.NoModifier))
        pv.mouseReleaseEvent(_ME(_ME.MouseButtonRelease, pt, pv.mapToGlobal(pt), Qt.LeftButton,
                                 Qt.NoButton, Qt.NoModifier))

    assert pv.morse_control_at(on_pv(mw.text)) is None          # le texte : on deplace la fenetre
    assert pv.morse_control_at(on_pv(mw.auto))[0] is mw.auto
    a0 = mw.auto.isChecked()
    press(on_pv(mw.auto, 0.1))
    assert mw.auto.isChecked() != a0
    press(on_pv(mw.auto, 0.1))
    assert mw.auto.isChecked() == a0
    sq0 = mw.squelch.value()
    press(on_pv(mw.squelch, 0.0))
    assert mw.squelch.value() == mw.squelch.minimum() and c["squelch_db"] == mw.squelch.minimum()
    mw.squelch.setValue(sq0)
    f0 = mw.filter.currentIndex()
    assert pv.morse_wheel(pv.morse_control_at(on_pv(mw.filter)), -1)
    assert mw.filter.currentIndex() == min(f0 + 1, mw.filter.count() - 1) != f0 or f0 == mw.filter.count() - 1
    mw.filter.setCurrentIndex(f0)
    mw.text.setPlainText("ABC")
    from PySide6.QtWidgets import QPushButton as _PB
    from stationlive.i18n import tr as _tr
    press(on_pv([b for b in mw.findChildren(_PB) if b.text() == _tr("Effacer")][0]))
    assert not mw.text.toPlainText()
    mw.show()
    mw.panel.setChecked(False)

    def mouse(kind, pt, btn=Qt.LeftButton):
        ev = QMouseEvent(kind, pt, pv.mapToGlobal(pt), btn, btn if kind != QMouseEvent.MouseButtonRelease
                         else Qt.NoButton, Qt.NoModifier)
        {QMouseEvent.MouseButtonPress: pv.mousePressEvent, QMouseEvent.MouseMove: pv.mouseMoveEvent,
         QMouseEvent.MouseButtonRelease: pv.mouseReleaseEvent}[kind](ev)

    from PySide6.QtGui import QMouseEvent  # noqa
    # plus de CW : la vitesse n'est plus affichee (elle ne varie plus sur le bruit)
    win.cw.last_good = time.time() - 10
    wait(0.5)
    assert comp.morse_key[2] == 0
    # glisser le texte vers le haut, puis l'agrandir par le coin
    r = pv.box_on_screen("morse")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    mouse(QMouseEvent.MouseMove, mid, Qt.NoButton)
    assert pv.hover == "morse"
    mouse(QMouseEvent.MouseButtonPress, mid)
    mouse(QMouseEvent.MouseMove, mid + QPointF(40, -250))
    mouse(QMouseEvent.MouseButtonRelease, mid + QPointF(40, -250))
    assert c["corner"] == "libre" and c["pos"][1] < 0.5, c["pos"]
    wait(0.5)
    r = pv.box_on_screen("morse")
    corner = QPointF(r[0] + r[2] - 2, r[1] + r[3] - 2)
    assert pv.grip_at(corner) == "morse"
    size0 = c["size"]
    mouse(QMouseEvent.MouseMove, corner, Qt.NoButton)
    mouse(QMouseEvent.MouseButtonPress, corner)
    mouse(QMouseEvent.MouseMove, corner + QPointF(80, 20))
    mouse(QMouseEvent.MouseButtonRelease, corner + QPointF(80, 20))
    assert c["size"] > size0, c["size"]
    pv.leaveEvent(None)
    wait(0.6)
    shot("3_deplace_et_agrandi.png")

    # squelch reglable dans la fenetre, garde dans les reglages
    mw.squelch.setValue(26)
    assert win.cw.squelch_db == 26 and config.load_config()["images"]["morse"]["squelch_db"] == 26
    # enregistrement de 30 s du son ecoute (raccourci a 0,3 s pour l'essai)
    win.cw.start_record(0.3)
    mw.recording, mw.rec_t0 = True, time.time()
    win.cw.feed(np.zeros(48000, np.float32))
    saved_wav = []
    mw._save_record = lambda snd: (saved_wav.append(snd), setattr(mw, "recording", False))
    wait(0.3)
    assert saved_wav and len(saved_wav[0]) == int(0.3 * 48000), saved_wav

    # reglages de l'encadre : 3 lignes, autre couleur ; gardes au prochain demarrage
    mw.lines.setValue(3)
    mw._swatch(mw.fg, "#7CFFB2")
    mw.apply()
    wait(0.5)
    saved = config.load_config()["images"]["morse"]
    assert saved["lines"] == 3 and saved["fg"] == "#7CFFB2" and saved["channel"] == 1

    # fenetre fermee, double-clic sur le texte : elle revient
    mw.close()
    wait(0.2)
    assert not win.cw.listening
    r = pv.box_on_screen("morse")
    mid = QPointF(r[0] + r[2] / 2, r[1] + r[3] / 2)
    pv.mouseDoubleClickEvent(QMouseEvent(QMouseEvent.MouseButtonDblClick, mid, pv.mapToGlobal(mid),
                                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert mw.isVisible() and win.cw.listening
    # case « sur la video » = bouton CW
    mw.show_video.setChecked(False)
    wait(0.4)
    assert not c["enabled"] and not win.extra_buttons["morse"].isChecked() and "morse" not in comp.boxes()
    # le texte reste quand LiveCam relance la station (changement de reglages)
    keep = win.cw.tail(100)
    win.start_station()
    assert win.station.cw is win.cw and win.cw.tail(100) == keep

    mw.close()
    win.station.stop()
    win._quit_sans_question = True   # 0.18.1 : pas de « Quitter LiveCam ? » dans les tests
    win.close()
    print("MORSE OK")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
    os._exit(0)
