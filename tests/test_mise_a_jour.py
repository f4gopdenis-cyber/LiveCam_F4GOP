# Mise a jour automatique : faux GitHub local (meme format de reponse que l'API des releases)
import hashlib, http.server, json, os, sys, tempfile, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
new_exe = b"#!/bin/sh\necho NOUVELLE > \"$(dirname \"$0\")/lance.txt\"\n"
digest = hashlib.sha256(new_exe).hexdigest()
state = {"digest": digest}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/latest":
            body = json.dumps({"tag_name": "v0.2.1", "body": "## Nouveautes\n- essai", "html_url": "http://x/v0.2.1",
                               "assets": [{"name": "StationLive_F4GOP.exe", "size": len(new_exe), "digest": "sha256:" + state["digest"],
                                           "browser_download_url": "http://127.0.0.1:%d/exe" % srv.server_address[1]}]}).encode()
        else:
            body = new_exe
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["STATIONLIVE_UPDATE_URL"] = "http://127.0.0.1:%d/latest" % srv.server_address[1]
from stationlive import updater
updater.LATEST_URL = os.environ["STATIONLIVE_UPDATE_URL"]
updater.WIN, updater.ASSET_NAME = True, "StationLive_F4GOP.exe"
ok = True
info = updater.check()
print("1. version en ligne :", info["version"], "| plus recente que 0.2.0 :", updater.newer(info["version"], "0.2.0"))
ok &= info["version"] == "0.2.1" and info["sha256"] == digest
state["digest"] = "0" * 64                                   # fichier abime : doit etre refuse
try:
    updater.download(updater.check()); print("2. ECHEC : fichier abime accepte"); ok = False
except ValueError as e:
    print("2. fichier abime refuse :", e)
state["digest"] = digest
path = updater.download(updater.check())
print("3. telecharge et verifie :", os.path.basename(path))
d = tempfile.mkdtemp(); exe = os.path.join(d, "StationLive_F4GOP.exe")
open(exe, "wb").write(b"ANCIENNE VERSION"); os.chmod(exe, 0o755)
sys.frozen, sys.executable = True, exe
os.chmod(path, 0o755); updater.WIN = False                   # (Linux : droit d'execution garde pour l'essai)
started = updater.install(path); time.sleep(1)
print("4. remplace et relance :", started, "| nouvelle version lancee :", open(os.path.join(d, "lance.txt")).read().strip(),
      "| ancien garde en .old :", os.path.exists(exe + ".old"))
ok &= started and os.path.exists(exe + ".old") and open(exe, "rb").read() == new_exe
updater.cleanup()
print("5. au demarrage suivant, .old efface :", not os.path.exists(exe + ".old"))
ok &= not os.path.exists(exe + ".old")
print("MISE A JOUR OK" if ok else "ECHEC")
