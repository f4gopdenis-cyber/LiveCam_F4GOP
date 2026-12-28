"""Essai avec le vrai Twitch sous Windows (a retirer avant main)."""
import base64, io, os, subprocess, sys, tempfile, time
os.environ["APPDATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from PySide6.QtWidgets import QApplication
from stationlive import cat, config, webview
print("WebView2 :", webview.version())
app = QApplication([])
from stationlive.ui import MainWindow
MainWindow.offer_ffmpeg = lambda s: None
cfg = config.load_config()
cfg.update(demo_rigs=True, check_updates=False, active_cameras=[0], scene="camera")
cfg["cameras"][0]["source"] = "test"; cfg["screen"]["enabled"] = False; cfg["weather"]["enabled"] = False
win = MainWindow(cfg, cat.Journal()); win.tchat.start = lambda c: None
scr = app.primaryScreen(); print("ecran", scr.size(), scr.devicePixelRatio())


def wait(sec, until=lambda: False):
    t0 = time.time()
    while time.time() - t0 < sec and not until():
        app.processEvents(); time.sleep(.01)


def photo(name):
    from PIL import Image, ImageGrab
    im = ImageGrab.grab().convert("RGB"); im.thumbnail((900, 900)); b = io.BytesIO(); im.save(b, "JPEG", quality=45)
    print("IMAGE %s %s FIN" % (name, base64.b64encode(b.getvalue()).decode()))


def procs():
    return subprocess.run(["tasklist", "/FI", "IMAGENAME eq msedgewebview2.exe"], capture_output=True, text=True).stdout.count("msedgewebview2")


SEEN = []


def play(channel, sec=25):
    seen = SEEN
    seen.clear()
    cfg["chat"]["channel"] = channel
    win.show_retour(True)
    old = win.player.on_state
    win.player.on_state = lambda s, i: (seen.append((s, i)), old(s, i))
    wait(sec, lambda: sum(s == "mesures" and bool(i.get("retard")) for s, i in seen) >= 2)
    print(channel, "fenetre a part" if win.player_win else "dans la colonne", seen, "processus", procs())
    return any(s == "lecture" for s, _ in seen)


mode = sys.argv[1]
win.show(); win.move(0, 0); win.resize(1500, 1000); wait(3)
ok = "sans lecteur"
if mode.startswith("lecteur"):
    ok = None
    for c in ("rifftrax", "food", "nasa", "bobross", "relaxbeats"):
        if play(c):
            ok = c; break
        win.show_retour(False); wait(.5)
    assert win.player_win is None or os.environ.get("QT_SCALE_FACTOR"), "devrait tenir dans la colonne"
    for k in range(5):                       # echange, plusieurs fois
        hwnd = int(win.player.winId()); win.swap_retour(k % 2 == 0); wait(1 if k in (1, 2) else 12)
        print("echange", k, win.swapped, "meme hwnd", hwnd == int(win.player.winId()), win.player.size(), SEEN[-3:])
        if k in (0, 3): photo(mode + "_echange%d" % k); assert SEEN[-1][0] == "mesures" and SEEN[-1][1]["pause"] is False
    for k in range(6): win.swap_retour(k % 2 == 1); wait(.7)          # tres vite
    wait(11); print("echanges rapides", SEEN[-3:]); assert SEEN[-1][0] == "mesures" and SEEN[-1][1]["pause"] is False
    wait(3); win.showMinimized(); wait(2); win.showNormal(); wait(11); print("apres retour de la barre des taches", SEEN[-5:]); assert SEEN[-1][1].get("pause") is False; photo(mode + "_restauree"); print("journal", [win.log.toPlainText()[-200:]])
    if mode == "lecteur_ouvert":
        pass                                 # quitter avec le lecteur encore ouvert
    else:
        win.show_retour(False); wait(4); print("apres S-metre, processus", procs())
        photo(mode + "_smetre")
win._quit_sans_question = True; win.close(); wait(3); print("apres fermeture, processus", procs())
print("compteurs", [(h.fn.__name__, h.count) for h in webview._Handler.alive.values()])
log = config.crash_log_path()
if os.path.exists(log): print(open(log, encoding="utf-8").read())
print("LECTEUR", mode, "OK" if ok else "ECHEC"); sys.stdout.flush()
if "brutal" in mode: os._exit(0 if ok else 1)
sys.exit(0 if ok else 1)
