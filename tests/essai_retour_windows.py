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


def play(channel, sec=25):
    seen = []
    cfg["chat"]["channel"] = channel
    win.show_retour(True)
    old = win.player.on_state
    win.player.on_state = lambda s, i: (seen.append((s, i)), old(s, i))
    wait(sec, lambda: sum(s == "mesures" and bool(i.get("retard")) for s, i in seen) >= 2)
    print(channel, "fenetre a part" if win.player_win else "dans la colonne", seen, "processus", procs())
    return any(s == "lecture" for s, _ in seen)


win.show(); win.move(0, 0); win.resize(1024, 1000); wait(3)
ok = None
for c in ("monstercat", "rifftrax", "relaxbeats", "lofigirl", "twitchgaming", "bobross", "nasa", "esl_csgo", "food"):
    if play(c):
        ok = c; break
    win.show_retour(False); wait(.5)
photo("1")
win.show_retour(False); wait(4); print("apres S-metre, processus", procs())
if ok:
    win.resize(1000, 640); wait(1); print("relance", play(ok)); photo("2"); win.show_retour(False); wait(1)
    # ouvrir et fermer vite, plusieurs fois
    for _ in range(6):
        win.show_retour(True); wait(.15); win.show_retour(False); wait(.05)
    wait(3); print("apres ouvertures rapides, processus", procs())
win.show_retour(False)
cfg["chat"]["channel"] = "radio_club_f6kbr"; play("radio_club_f6kbr", 15); photo("3")
win._quit_sans_question = True; win.close(); wait(4); print("apres fermeture, processus", procs())
log = config.crash_log_path()
if os.path.exists(log): print(open(log, encoding="utf-8").read())
print("LECTEUR", "OK" if ok else "ECHEC"); sys.stdout.flush(); os._exit(0 if ok else 1)
