"""0.22.0 : tchat Twitch (faux serveur) : lecture sans compte, message choisi affiche sur la video,
messages effaces par un moderateur retires, reconnexion apres une coupure."""
import os
import socket
import sys
import tempfile
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SHOTS = os.environ.get("LIVECAM_SHOTS")

from stationlive import cat, tchat  # noqa: E402


class FakeTwitch:
    """Serveur IRC minimal sur le PC : garde ce que LiveCam envoie."""

    def __init__(self):
        self.srv = socket.create_server(("127.0.0.1", 0))
        self.got, self.conns = [], []
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            c, _ = self.srv.accept()
            self.conns.append(c)
            threading.Thread(target=self.read, args=(c,), daemon=True).start()

    def read(self, c):
        f = c.makefile("r", encoding="utf-8")
        try:
            for line in f:
                line = line.strip()
                self.got.append(line)
                if line.startswith("JOIN") and "inconnue" not in line:
                    chan = line.split()[1]
                    c.sendall((":justinfan1!x@x JOIN %s\r\n@emote-only=0;room-id=1 :tmi.twitch.tv ROOMSTATE %s\r\n"
                               % (chan, chan)).encode())
        except OSError:
            pass

    def send(self, text):
        self.conns[-1].sendall(text.encode("utf-8"))

    def say(self, mid, name, text, color=""):
        self.send("@badges=;color=%s;display-name=%s;id=%s :%s!%s@%s.tmi.twitch.tv PRIVMSG #f4gop :%s\r\n"
                  % (color, name, mid, name.lower(), name.lower(), name.lower(), text))


def until(cond, sec=8, step=lambda: None):
    t0 = time.time()
    while time.time() - t0 < sec:
        step()
        if cond():
            return True
        time.sleep(0.02)
    return False


def texts(chat):
    return [m.text for m in chat.snapshot()[2]]


def test_reader(fake):
    for t in ("F4GOP", "#f4gop", "https://www.twitch.tv/F4GOP", "twitch.tv/popout/f4gop/chat", " f4gop "):
        assert tchat.channel_name(t) == "f4gop", t
    for t in ("", "deux mots", "a\r\nJOIN #b", "é", "x" * 26):
        assert tchat.channel_name(t) == "", t
    tags, who, cmd, params = tchat.parse(r"@a=un\sdeux\:\\;b= :nom!n@h PRIVMSG #c :salut : toi")
    assert tags == {"a": "un deux;\\", "b": ""} and (who, cmd, params) == ("nom", "PRIVMSG", ["#c", "salut : toi"])

    chat = tchat.Chat(cat.Journal())
    chat.start("F4GOP")
    assert until(lambda: chat.state == "on")
    assert not any(line.startswith("PASS") for line in fake.got) and "JOIN #f4gop" in fake.got
    assert any(line.startswith("NICK justinfan") for line in fake.got)
    fake.send("PING :abc\r\n")
    assert until(lambda: "PONG :abc" in fake.got)

    # un message coupe en deux paquets, au milieu d'une lettre accentuee
    raw = "@color=#FF0000;display-name=Élise;id=m1 :elise!e@e PRIVMSG #f4gop :à bientôt\r\n".encode("utf-8")
    cut = raw.index("ô".encode()) + 1
    fake.conns[-1].sendall(raw[:cut])
    time.sleep(0.1)
    fake.conns[-1].sendall(raw[cut:])
    fake.say("m2", "Bob", "\x01ACTION salue\x01")
    fake.say("m3", "Bob", "encore")
    assert until(lambda: len(texts(chat)) == 3)
    m1, m2, m3 = chat.snapshot()[2]
    assert (m1.name, m1.color, m1.text, m2.text, m2.color) == ("Élise", "#FF0000", "à bientôt", "salue", "")

    # duree d'affichage
    chat.show(m1, 0.2)
    assert chat.shown() is m1
    time.sleep(0.3)
    assert chat.shown() is None
    # efface par un moderateur : aussi sur la video
    chat.show(m1)
    fake.send("@login=elise;target-msg-id=m1 :tmi.twitch.tv CLEARMSG #f4gop :à bientôt\r\n")
    assert until(lambda: texts(chat) == ["salue", "encore"]) and chat.shown() is None
    chat.show(m3)
    fake.send("@ban-duration=600 :tmi.twitch.tv CLEARCHAT #f4gop :bob\r\n")
    assert until(lambda: texts(chat) == []) and chat.shown() is None

    # coupure : LiveCam revient tout seul
    # message ecrit dans LiveCam : il reste quand Twitch vide le tchat
    own = chat.add_own("F4GOP", "bonjour")
    chat.show(own)
    fake.say("mx", "Bob", "x")
    assert until(lambda: texts(chat) == ["bonjour", "x"])
    fake.send(":tmi.twitch.tv CLEARCHAT #f4gop\r\n")
    assert until(lambda: texts(chat) == ["bonjour"]) and chat.shown() is own
    n = len(fake.conns)
    fake.conns[-1].shutdown(socket.SHUT_RDWR)
    assert until(lambda: chat.state == "lost") and until(lambda: len(fake.conns) > n and chat.state == "on")
    fake.say("m4", "Bob", "de retour")
    assert until(lambda: texts(chat) == ["bonjour", "de retour"])
    # chaine qui n'existe pas
    tchat.JOIN_WAIT = 0.5
    chat.start("inconnue")
    assert until(lambda: chat.state == "silent") and texts(chat) == []
    tchat.JOIN_WAIT = 15
    chat.stop()
    assert chat.state == "off"
    print("1. lecture, moderation, reconnexion")


def test_window(fake):
    try:
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : partie fenetre sautee" % e)
        return
    from stationlive import config, extras
    app = QApplication.instance() or QApplication([])

    # dessin : largeur choisie, jamais plus de la moitie de l'image, meme avec un message de 500 lettres
    c = config.DEFAULT_CONFIG["images"]["tchat"]
    for W, H in ((854, 480), (1280, 720), (1920, 1080)):
        for text in ("73", "bla " * 125, "x" * 500):
            p = extras.chat_patch(c, W, H, H // 6, H / 1080.0, "F4XYZ", "#0000FF", text)
            assert p.src.shape[1] == int(W * 0.55) and p.src.shape[0] <= H * 0.5, (W, text[:5], p.src.shape)
            assert p.y + p.src.shape[0] <= H - H // 6

    from stationlive.ui import MainWindow
    MainWindow.offer_ffmpeg = lambda self: None
    cfg = config.load_config()
    assert cfg["chat"] == {"channel": "", "seconds": 15, "send": False}
    cfg.update(demo_rigs=True, check_updates=False, scene="camera", active_cameras=[0])
    cfg["cameras"][0]["source"] = "test"
    cfg["screen"]["enabled"] = False
    cfg["weather"]["enabled"] = False
    win = MainWindow(cfg, cat.Journal())
    win.resize(1280, 860)
    win.show()

    def step():
        app.processEvents()

    def shot(name):
        if SHOTS:
            win.grab().save(os.path.join(SHOTS, name))

    panel = win.chat_panel
    comp = win.station.compositor
    assert until(lambda: comp.boxes() is not None and win.preview.pixmap() and not win.preview.pixmap().isNull(), step=step)
    assert win.tabs.currentWidget() is win.log and panel.pages.currentIndex() == 0      # sans chaine : le journal
    win.tabs.setCurrentWidget(panel)
    until(lambda: False, 0.4, step)
    shot("1_choix_de_la_chaine.png")
    # son propre message, meme sans chaine
    assert not panel.b_own.isEnabled()
    QTest.keyClicks(panel.own, "  QRT dans 5 minutes ")
    assert panel.b_own.isEnabled()
    QTest.keyClick(panel.own, Qt.Key_Return)
    assert panel.own.text() == "" and not panel.b_own.isEnabled()
    assert until(lambda: "tchat" in comp.boxes(), step=step)
    # 0.22.2 : au bouton, deux messages de suite sans recliquer dans la ligne
    QTest.mouseClick(panel.own, Qt.LeftButton)
    for text in ("un", "Sans micro"):
        for ch in text:
            QTest.keyClick(app.focusWidget(), ch)
        assert panel.own.text() == text, (panel.own.text(), app.focusWidget())
        QTest.mouseClick(panel.b_own, Qt.LeftButton)
        assert win.tchat.shown().text == text and cfg["chat"]["seconds"] == 15
    panel.own.setText("QRT dans 5 minutes")
    panel.show_own()
    m = win.tchat.shown()
    assert (m.name, m.text) == (cfg["callsign"], "QRT dans 5 minutes")
    panel.b_hide.click()
    panel.channel.setText("https://www.twitch.tv/F4GOP")
    panel.use_channel()
    assert cfg["chat"]["channel"] == "f4gop"
    assert until(lambda: win.tchat.state == "on" and panel.pages.currentIndex() == 1, step=step)
    for i, (name, color, text) in enumerate((
            ("F1ABC", "#1E90FF", "Bonsoir Denis, bonsoir à tous !"), ("radio_marie", "#D2691E", "Super image ce soir"),
            ("F8XYZ", "#8A2BE2", "Reçu 59 à Lyon sur 40 m, bravo pour la station !"),
            ("ON4DEF", "#B22222", "Quelle antenne <b>utilises-tu</b> ?"), ("jeanmi_14", "", "73 à tous depuis Caen"))):
        fake.say("w%d" % i, name, text, color)
    assert until(lambda: panel.list.count() == 5, step=step)
    until(lambda: False, 0.4, step)

    # clic sur un message : il est sur la video ; un autre le remplace
    def click(i):
        r = panel.list.visualItemRect(panel.list.item(i))
        QTest.mouseClick(panel.list.viewport(), Qt.LeftButton, Qt.NoModifier, r.center())
    click(4)
    assert until(lambda: "tchat" in comp.boxes(), step=step) and win.tchat.shown().id == "w4"
    panel.list.scrollToTop()
    until(lambda: False, 0.2, step)
    click(2)
    assert win.tchat.shown().id == "w2" and panel.delegate.live == "w2" and panel.b_hide.isEnabled()
    until(lambda: False, 0.5, step)
    shot("2_message_sur_la_video.png")
    if SHOTS:
        import cv2
        cv2.imwrite(os.path.join(SHOTS, "3_image_du_direct.png"), win.station.latest)

    # molette sur le message : il grandit
    x, y, w, h = win.preview.box_on_screen("tchat")
    pos = QPointF(x + w / 2, y + h / 2)
    size = cfg["images"]["tchat"]["size"]
    QApplication.sendEvent(win.preview, QWheelEvent(pos, QPointF(win.preview.mapToGlobal(pos.toPoint())), QPoint(),
                                                    QPoint(0, 120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
    assert cfg["images"]["tchat"]["size"] > size
    panel.b_hide.click()
    assert until(lambda: "tchat" not in comp.boxes(), step=step) and not panel.b_hide.isEnabled()

    # son propre message rejoint la liste, rien ne part vers Twitch
    sent = len(fake.got)
    panel.own.setText("Merci à tous, 73 !")
    panel.b_own.click()
    assert until(lambda: panel.list.count() == 6 and "tchat" in comp.boxes(), step=step)
    until(lambda: False, 0.5, step)
    shot("6_mon_message.png")
    assert panel.delegate.live == win.tchat.shown().id and len(fake.got) == sent
    # moderation : la ligne disparait
    fake.send("@login=x;target-msg-id=w1 :tmi.twitch.tv CLEARMSG #f4gop :x\r\n")
    assert until(lambda: panel.list.count() == 5, step=step)
    # les reglages redemarrent les sources : le tchat continue
    n = len(fake.conns)
    win.start_station()
    assert win.station.tchat is win.tchat and win.tchat.state == "on" and len(fake.conns) == n
    for size, name in (((1280, 632), "4_portable.png"), ((760, 360), "5_petite.png")):
        win.resize(*size)
        until(lambda: False, 0.6, step)
        shot(name)
    win._quit_sans_question = True
    win.close()
    assert win.tchat.state == "off"
    print("2. fenetre et video")

    # 3. compte connecte : le message part aussi vers Twitch et n'apparait qu'une fois
    from stationlive import twitch
    cfg["stream"]["twitch"].update(client_id="essai", refresh="R1", login="f4gop", user_id="1")
    cfg["chat"]["send"] = True
    out = []
    answer = [None]

    def send_chat(c, channel, text):
        out.append((channel, text))
        if answer[0]:
            raise twitch.TwitchError(answer[0])
    twitch.send_chat = send_chat
    win = MainWindow(cfg, cat.Journal())
    win.resize(1280, 632)
    win.show()
    panel = win.chat_panel
    assert panel.send.isChecked() and until(lambda: win.tchat.state == "on", step=step)
    panel.own.setText("Bonsoir Twitch")
    panel.b_own.click()
    assert until(lambda: out == [("f4gop", "Bonsoir Twitch")], step=step)
    fake.say("e1", "F4GOP", "Bonsoir Twitch")
    fake.say("e2", "F4GOP", "autre")
    assert until(lambda: texts(win.tchat) == ["Bonsoir Twitch", "autre"], step=step)
    until(lambda: False, 0.5, step)
    shot("7_case_twitch.png")
    answer[0] = "trop rapide"
    panel.own.setText("encore")
    panel.b_own.click()
    assert until(lambda: "trop rapide" in panel.info.text() and panel.info.isVisible(), step=step)
    panel.send.click()
    assert cfg["chat"]["send"] is False
    panel.own.setText("video seulement")
    panel.b_own.click()
    until(lambda: False, 0.3, step)
    assert len(out) == 2 and win.tchat.shown().text == "video seulement"
    win._quit_sans_question = True
    win.close()
    print("3. envoi vers Twitch")

    # 4. direct sur la chaine d'un radio-club, tchat ecrit avec son propre compte (0.22.3)
    from PySide6.QtWidgets import QDialog, QMessageBox
    from PySide6.QtTest import QTest as Q
    from stationlive import ui

    class Login:
        result = {"refresh": "R9", "login": "f4moi", "name": "F4moi", "user_id": "5", "key": "live_5_MOI"}

        def __init__(self, *a):
            pass

        def exec(self):
            return QDialog.Accepted
    ui.TwitchLoginDialog = Login
    answer[0] = None
    del out[:]
    vide = {"refresh": "", "login": "", "name": "", "user_id": "", "keep_key": False}
    cfg["stream"]["twitch"].update(vide)
    cfg["stream"]["key"] = "live_9_CLUB"
    cfg["chat"].update(channel="f6club", send=False)
    win = MainWindow(cfg, cat.Journal())
    win.show()
    panel = win.chat_panel
    assert until(lambda: win.tchat.state == "on", step=step)
    panel.send.click()
    assert panel.send.isChecked() and cfg["stream"]["key"] == "live_9_CLUB" and cfg["stream"]["twitch"]["keep_key"]
    assert until(lambda: win.tchat.channel == "f6club" and "f6club" in panel.send.toolTip(), step=step)
    panel.own.setText("bonsoir le club")
    panel.b_own.click()
    assert until(lambda: "f6club" in panel.info.text() and panel.info.isVisible(), step=step)
    assert out == [("f6club", "bonsoir le club")]
    # Reglages : garder la cle du club, la remplacer, ou en coller une autre
    for rep, key, keep in ((QMessageBox.No, "live_9_CLUB", True), (QMessageBox.Yes, "live_5_MOI", False)):
        QMessageBox.question = staticmethod(lambda *a, r=rep: r)
        cfg["stream"]["twitch"].update(vide)
        dlg = ui.SettingsDialog(cfg, win.station, win)
        dlg.twitch_login_logout()
        assert dlg.t_key.text() == key and dlg.tw_acc["keep_key"] is keep
    dlg.t_key.clear()
    Q.keyClicks(dlg.t_key, "live_9_CLUB")
    dlg.accept()
    assert cfg["stream"]["key"] == "live_9_CLUB" and cfg["stream"]["twitch"]["keep_key"] is True
    win._quit_sans_question = True
    win.close()
    print("4. chaine d'un radio-club")


if __name__ == "__main__":
    server = FakeTwitch()
    tchat.Chat._connect = lambda self: socket.create_connection(server.srv.getsockname(), timeout=5)
    test_reader(server)
    test_window(server)
    print("TCHAT OK")
    sys.stdout.flush()
    os._exit(0)
