"""0.23.0 : alerte quand le direct coupe : retour de la chaine (faux Twitch), bandeau rouge, bouton
« Reprendre », et connexion bloquee sans erreur (vrai FFmpeg vers un faux serveur mis en pause)."""
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")

from stationlive import antenne, cat, config, twitch  # noqa: E402

ONLINE = {"v": False}


def is_online(cfg, channel):
    assert channel == "radio_club_f6kbr"
    if isinstance(ONLINE["v"], Exception):
        raise ONLINE["v"]
    return ONLINE["v"]


def until(cond, timeout=10, step=lambda: None):
    end = time.time() + timeout
    while time.time() < end:
        step()
        if cond():
            return True
        time.sleep(0.02)
    return False


def club(cfg):
    cfg["stream"].update(key="live_9_CLUB")
    cfg["stream"]["twitch"].update(client_id="essai", refresh="R1", login="f4gop", user_id="1", keep_key=True)
    cfg["chat"]["channel"] = "radio_club_f6kbr"
    return cfg


def test_watch():
    cfg = club(config.load_config())
    assert antenne.watched_channel(cfg) == "radio_club_f6kbr"
    cfg["stream"]["twitch"]["keep_key"] = False
    assert antenne.watched_channel(cfg) == "f4gop"
    cfg["stream"]["twitch"]["keep_key"] = True
    antenne.POLL, antenne.GRACE = 0.05, 0.6
    w = antenne.Watch()
    w.start(cfg)
    until(lambda: False, 0.3)
    assert w.state == "wait"                       # Twitch met du temps a voir la chaine : pas d'alerte
    assert until(lambda: w.state == "never")
    ONLINE["v"] = True
    assert until(lambda: w.state == "on")
    ONLINE["v"] = OSError("coupure")               # Internet : on ne sait pas, donc pas d'alerte
    assert until(lambda: w.state == "unknown")
    ONLINE["v"] = False
    assert until(lambda: w.state == "cut")
    ONLINE["v"] = OSError("coupure")               # une coupure annoncee reste affichee
    until(lambda: False, 0.2)
    assert w.state == "cut"
    ONLINE["v"] = False
    w.grace()                                      # reprise demandee
    until(lambda: False, 0.3)
    assert w.state == "wait"
    w.stop()
    cfg["stream"]["twitch"]["refresh"] = ""
    w.start(cfg)
    assert w.state == "account"
    w.stop()
    # une seule reponse « hors ligne » ne suffit pas
    w = antenne.Watch()
    w._since = time.monotonic() - 100
    w._answer(True)
    w._answer(False)
    assert w.state == "on"
    w._answer(False)
    assert w.state == "cut"
    print("1. retour de la chaine")


def test_stall():
    """Le serveur ne lit plus rien, sans fermer : FFmpeg ne signale aucune erreur."""
    from stationlive import encoder
    ff = encoder.find_ffmpeg()
    if not ff or sys.platform == "win32":
        print("FFmpeg absent : connexion bloquee non essayee")
        return
    try:
        import numpy as np
    except ImportError:
        print("numpy absent : connexion bloquee non essayee")
        return
    port = encoder.free_port()
    url = "rtmp://127.0.0.1:%d/app/essai" % port

    def server():
        p = subprocess.Popen([ff, "-loglevel", "error", "-listen", "1", "-i", url, "-f", "null", "-"],
                             stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)
        return p
    encoder.STALL = 4
    st = dict(config.DEFAULT_CONFIG["stream"], bitrate=6000)
    journal = cat.Journal()
    enc = encoder.Encoder(ff, 640, 360, 30, url, "libx264", st, journal, encoder.ffmpeg_version(ff))
    stop = threading.Event()
    rng = np.random.default_rng(1)
    pool = [rng.integers(0, 255, (360, 640, 3), dtype=np.uint8) for _ in range(8)]

    def feed():
        n = 0
        while not stop.is_set():
            enc.push_video(pool[n % 8])
            enc.push_audio(b"\0" * 6400)
            n += 1
            time.sleep(1 / 30)
    threading.Thread(target=feed, daemon=True).start()
    srv = server()
    srv2 = None
    try:
        enc.start()
        assert until(lambda: enc.stats["frames"] > 30, 20), enc.stats
        srv.send_signal(signal.SIGSTOP)
        t0 = time.time()
        assert until(lambda: enc.stats["restarts"] == 1, 40), enc.stats
        print("   blocage vu en %.0f s" % (time.time() - t0))
        srv.kill()
        srv.wait()
        srv2 = server()
        assert until(lambda: enc.stats["state"] == "en direct" and enc.stats["frames"] > 30, 25), enc.stats
        # bouton : nouvelle connexion tout de suite
        n = enc.stats["restarts"]
        enc.resume()
        assert until(lambda: enc.stats["restarts"] > n, 3)
    finally:
        stop.set()
        enc.stop()
        for p in (srv, srv2):
            if p:
                p.kill()
    assert enc.stats["state"] == "arrete"
    assert any("Plus rien ne part" in x for x in journal.since(0)[1])
    print("2. connexion bloquee : vue, et le direct reprend")


def test_window():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : partie fenetre sautee" % e)
        return
    from stationlive import ui
    app = QApplication.instance() or QApplication([])
    ui.MainWindow.offer_ffmpeg = lambda self: None
    beeps = []
    ui.QApplication.beep = staticmethod(lambda: beeps.append(1))
    cfg = club(config.load_config())
    cfg.update(demo_rigs=True, check_updates=False, scene="camera", active_cameras=[0], callsign="F6KBR")
    cfg["cameras"][0]["source"] = "test"
    cfg["screen"]["enabled"] = False
    cfg["weather"]["enabled"] = False
    ui.tchat.Chat.start = lambda self, channel: None           # pas de reseau
    win = ui.MainWindow(cfg, cat.Journal())
    win.resize(1280, 860)
    win.show()

    class Enc:
        encoder, error, resumed = "libx264", None, 0

        def __init__(self):
            self.stats = {"state": "en direct", "fps": 30.0, "bitrate": 4500.0, "speed": 1.0, "drop": 0, "dup": 0,
                          "since": time.time() - 754, "restarts": 0, "frames": 900}

        def resume(self):
            self.resumed += 1

        def stop(self):
            pass

        def push_video(self, f):
            pass
        push_audio = push_video

    def go_live():
        win.station.encoder = Enc()
    win.station.go_live = go_live

    def step():
        app.processEvents()

    def shot(name):
        if SHOTS:
            until(lambda: False, 0.6, step)
            win.grab().save(os.path.join(SHOTS, name))
    until(lambda: False, 1, step)
    antenne.POLL, antenne.GRACE = 0.1, 1.0
    ONLINE["v"] = True
    win.toggle_live()
    enc = win.station.encoder
    assert until(lambda: "radio_club_f6kbr en ligne" in win.status.text(), step=step), win.status.text()
    assert not win.cut_bar.isVisible()
    shot("1_en_ligne.png")
    until(lambda: False, 1.2, step)
    ONLINE["v"] = False
    assert until(lambda: win.cut_bar.isVisible(), step=step)
    assert win.cut_lbl.text() == "DIRECT TERMINÉ" and "hors ligne" in win.status.text() and beeps == [1]
    assert win.status.text().startswith("DIRECT TERMINÉ")
    shot("2_direct_coupe.png")
    win.cut_btn.click()
    assert enc.resumed == 1 and not win.cut_bar.isVisible()
    # coupure vue par LiveCam lui-meme, puis reprise : pas de fausse alerte pendant le retard de Twitch
    enc.stats.update(state="reconnexion", restarts=1)
    assert until(lambda: win.cut_lbl.text() == "DIRECT TERMINÉ" and win.cut_bar.isVisible(), step=step)
    shot("3_reconnexion.png")
    enc.stats["state"] = "en direct"
    assert until(lambda: not win.cut_bar.isVisible(), step=step)
    until(lambda: False, 0.5, step)
    assert not win.cut_bar.isVisible() and "attente" in win.status.text()
    ONLINE["v"] = True
    assert until(lambda: "en ligne" in win.status.text(), step=step)
    assert len(beeps) == 2
    # petite fenetre : le bandeau ne bloque pas la reduction
    ONLINE["v"] = False
    assert until(lambda: win.cut_bar.isVisible(), step=step)
    win.resize(640, 480)
    until(lambda: False, 0.4, step)
    assert win.width() <= 760 and win.cut_btn.isVisible(), win.width()
    shot("4_petite_fenetre.png")
    win.toggle_live()
    assert not win.cut_bar.isVisible() and win.watch.state == "off"
    # test de bande passante : la chaine n'est jamais en ligne, donc pas de verification
    cfg["stream"]["bandwidth_test"] = True
    win.toggle_live()
    assert win.watch.state == "off"
    until(lambda: False, 0.4, step)
    assert not win.cut_bar.isVisible()
    win.toggle_live()
    win._quit_sans_question = True
    win.close()
    print("3. bandeau rouge et bouton")


if __name__ == "__main__":
    twitch.is_online = is_online
    test_watch()
    test_stall()
    test_window()
    print("COUPURE OK")
    sys.stdout.flush()
    os._exit(0)
