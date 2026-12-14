# Mise a jour automatique (systeme TxPix : zip du dossier programme) avec un faux GitHub local
import hashlib, http.server, io, json, os, sys, tempfile, threading, time, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

def make_zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return b.getvalue()

prog = "#!/bin/sh\necho NOUVELLE > \"$(dirname \"$0\")/lance.txt\"\n"
good = make_zip({"StationLive_F4GOP/StationLive_F4GOP": prog, "StationLive_F4GOP/_internal/version.txt": "0.2.1"})
evil = make_zip({"StationLive_F4GOP/StationLive_F4GOP": prog, "../../piege.txt": "x"})
state = {"zip": good, "digest": hashlib.sha256(good).hexdigest()}

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/latest":
            body = json.dumps({"tag_name": "v0.2.1", "body": "essai", "html_url": "http://x",
                               "assets": [{"name": "StationLive_F4GOP_Windows.zip", "size": len(state["zip"]),
                                           "digest": "sha256:" + state["digest"],
                                           "browser_download_url": "http://127.0.0.1:%d/z.zip" % srv.server_address[1]}]}).encode()
        else:
            body = state["zip"]
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["STATIONLIVE_UPDATE_URL"] = "http://127.0.0.1:%d/latest" % srv.server_address[1]
from stationlive import updater
updater.LATEST_URL = os.environ["STATIONLIVE_UPDATE_URL"]
updater.ASSET_NAME = "StationLive_F4GOP_Windows.zip"      # le zip publie pour Windows
ok = True
info = updater.check()
print("1. version en ligne :", info["version"], "| plus recente que 0.2.0 :", updater.newer(info["version"], "0.2.0"))
ok &= info["version"] == "0.2.1"
state["digest"] = "0" * 64
try:
    updater.download(updater.check()); print("2. ECHEC : fichier abime accepte"); ok = False
except ValueError as e:
    print("2. fichier abime refuse :", e)
state["zip"], state["digest"] = evil, hashlib.sha256(evil).hexdigest()
try:
    updater.download(updater.check()); print("3. ECHEC : zip piege accepte"); ok = False
except ValueError as e:
    print("3. zip piege (fichier hors du dossier) refuse :", e)
state["zip"], state["digest"] = good, hashlib.sha256(good).hexdigest()
folder = updater.download(updater.check())
print("4. telecharge, verifie, decompresse :", os.path.basename(folder))
app = tempfile.mkdtemp()
os.makedirs(os.path.join(app, "_internal")); open(os.path.join(app, "_internal", "version.txt"), "w").write("0.2.0")
os.chmod(os.path.join(folder, "StationLive_F4GOP"), 0o755)
import subprocess
dummy = subprocess.Popen(["sleep", "1"])        # le programme « ouvert » que le script attend
threading.Thread(target=dummy.wait, daemon=True).start()   # il se ferme vraiment (pas de processus zombie)
updater.install(folder, pid=dummy.pid, app=app)
time.sleep(4)
v = open(os.path.join(app, "_internal", "version.txt")).read()
lance = os.path.exists(os.path.join(app, "lance.txt"))
print("5. apres fermeture : _internal remplace (%s), nouvelle version relancee : %s" % (v, lance))
ok &= v == "0.2.1" and lance
print("6. resultat lu au demarrage suivant :", updater.cleanup())
print("MISE A JOUR OK" if ok else "ECHEC")
