"""0.7.0 : connexion au compte Twitch (Device Code Flow) avec un faux serveur Twitch local.
L'OM « accepte » au 3e essai ; jetons de renouvellement à usage unique, comme chez Twitch."""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["APPDATA"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_essai_twitch")
from stationlive import twitch  # noqa: E402

CID = "clientidessai"
STATE = {"polls": 0, "refresh": {"R1"}, "key": "live_123_ABC", "chat": [], "valid": None, "sent": True}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        u = urlparse(self.path)
        if u.path == "/helix/chat/messages":                  # 0.22.1 : ecrire dans le tchat
            tok = self.headers.get("Authorization", "")[7:]
            if tok != STATE["valid"] or self.headers.get("Client-Id") != CID:
                return self.send(401, {"status": 401, "message": "Invalid OAuth token"})
            to = parse_qs(u.query)
            STATE["chat"].append((to["broadcaster_id"][0], to["sender_id"][0], json.loads(body)["message"]))
            return self.send(200, {"data": [{"message_id": "x", "is_sent": STATE["sent"], "drop_reason":
                                             None if STATE["sent"] else {"code": "c", "message": "trop rapide"}}]})
        q = {k: v[0] for k, v in parse_qs(body).items()}
        if q.get("client_id") != CID:
            return self.send(400, {"status": 400, "message": "invalid client"})
        if self.path == "/oauth2/device":
            assert q["scopes"] == "channel:read:stream_key user:write:chat"
            return self.send(200, {"device_code": "DEV", "user_code": "ABCD-EFGH", "interval": 1,
                                   "expires_in": 1800, "verification_uri": "https://www.twitch.tv/activate"})
        if self.path == "/oauth2/token" and q.get("grant_type", "").endswith("device_code"):
            STATE["polls"] += 1
            if STATE["polls"] < 3:
                return self.send(400, {"status": 400, "message": "authorization_pending"})
            return self.send(200, {"access_token": "A1", "refresh_token": "R1", "expires_in": 14400})
        if self.path == "/oauth2/token" and q.get("grant_type") == "refresh_token":
            r = q.get("refresh_token")
            if r not in STATE["refresh"]:
                return self.send(400, {"status": 400, "message": "Invalid refresh token"})
            STATE["refresh"].discard(r)                       # usage unique
            new = "R%d" % (int(r[1:]) + 1)
            STATE["refresh"].add(new)
            STATE["valid"] = "A" + new[1:]
            return self.send(200, {"access_token": "A" + new[1:], "refresh_token": new})
        self.send(404, {"message": "?"})

    def do_GET(self):
        if self.headers.get("Client-Id") != CID or not self.headers.get("Authorization", "").startswith("Bearer A"):
            return self.send(401, {"status": 401, "message": "Invalid OAuth token"})
        u = urlparse(self.path)
        if u.path == "/helix/users":
            who = parse_qs(u.query).get("login", ["f4gop"])[0]
            if who != "f4gop":
                return self.send(200, {"data": [{"id": "77", "login": who}] if who == "ami" else []})
            return self.send(200, {"data": [{"id": "4242", "login": "f4gop", "display_name": "F4GOP"}]})
        if u.path == "/helix/streams":                        # 0.23.0 : chaine en ligne ?
            who = parse_qs(u.query)["user_login"][0]
            return self.send(200, {"data": [{"user_login": who, "type": "live"}] if who == "ami" else []})
        if u.path == "/helix/streams/key":
            assert parse_qs(u.query)["broadcaster_id"] == ["4242"]
            return self.send(200, {"data": [{"stream_key": STATE["key"]}]})
        self.send(404, {"message": "?"})


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    twitch.ID_URL, twitch.API_URL = base + "/oauth2", base + "/helix"

    twitch.CLIENT_ID = ""                  # celui de LiveCam ne sert pas aux essais
    # 1. pas de Client ID : pas de connexion, pas d'erreur
    cfg = {"stream": {"key": "ancienne", "twitch": {"refresh": "R1"}}}
    assert twitch.client_id(cfg) == "" and twitch.refresh_key(cfg) == (False, None)
    print("1. sans Client ID : rien n'est tenté")

    # 2. connexion : le code, l'attente (2 « authorization_pending »), le compte et la clé
    dev = twitch.start_device(CID)
    assert dev["user_code"] == "ABCD-EFGH"
    t0 = time.time()
    tok = twitch.wait_login(CID, dev)
    acc = twitch.account(CID, tok["access_token"])
    assert STATE["polls"] == 3 and acc == {"user_id": "4242", "login": "f4gop", "name": "F4GOP",
                                           "key": "live_123_ABC"}, acc
    print("2. connexion : code %s, accord après %d essais (%.1f s), compte %s, clé lue"
          % (dev["user_code"], STATE["polls"], time.time() - t0, acc["name"]))

    # 3. annulation pendant l'attente
    STATE["polls"] = -100
    assert twitch.wait_login(CID, dev, stop=lambda: True) is None
    print("3. annulation : l'attente s'arrête")

    # 4. avant le direct : clé relue (changée sur Twitch), jeton renouvelé (usage unique)
    cfg = {"stream": {"key": "ancienne", "twitch": {"client_id": CID, "refresh": "R1", "name": "F4GOP"}}}
    STATE["key"] = "live_123_NOUVELLE"
    assert twitch.refresh_key(cfg) == (True, "F4GOP")
    assert cfg["stream"]["key"] == "live_123_NOUVELLE" and cfg["stream"]["twitch"]["refresh"] == "R2"
    assert twitch.refresh_key(cfg)[0] and cfg["stream"]["twitch"]["refresh"] == "R3"
    # 0.22.3 : direct sur la chaine d'un radio-club : sa cle n'est jamais remplacee
    club = {"stream": {"key": "live_9_CLUB", "twitch": {"client_id": CID, "refresh": "R3", "keep_key": True}}}
    assert twitch.refresh_key(club) == (False, None) and club["stream"]["key"] == "live_9_CLUB"
    print("4. avant le direct : nouvelle clé relue, jeton renouvelé R1 -> R2 -> R3")

    # 5. jeton expiré : effacé (reconnexion demandée), la clé enregistrée reste
    cfg["stream"]["twitch"]["refresh"] = "R1"
    try:
        twitch.refresh_key(cfg)
        raise AssertionError("aurait dû échouer")
    except twitch.TwitchError as e:
        assert e.message == "Invalid refresh token"
    assert cfg["stream"]["twitch"]["refresh"] == "" and cfg["stream"]["key"] == "live_123_NOUVELLE"
    print("5. jeton expiré : reconnexion demandée, la clé enregistrée sert toujours")

    # 5b. message envoye dans le tchat : sa chaine ou une autre, jeton renouvele quand il a expire
    tw = cfg["stream"]["twitch"]
    assert not twitch.can_send(cfg)
    tw.update(refresh="R3", user_id="4242", login="f4gop")
    assert twitch.can_send(cfg)
    twitch.send_chat(cfg, "", "bonjour à tous & 73")
    assert tw["refresh"] == "R3"
    twitch.send_chat(cfg, "ami", "salut")
    assert tw["refresh"] == "R3"                              # meme jeton d'acces
    STATE["valid"] = "autre"                                   # jeton d'acces expire
    twitch.send_chat(cfg, "f4gop", "encore")
    assert tw["refresh"] == "R4" and STATE["chat"] == [("4242", "4242", "bonjour à tous & 73"),
                                                        ("77", "4242", "salut"), ("4242", "4242", "encore")]
    for chan, sent, why in (("personne", True, "personne"), ("", False, "trop rapide")):
        STATE["sent"] = sent
        try:
            twitch.send_chat(cfg, chan, "x")
            raise AssertionError("aurait dû échouer")
        except twitch.TwitchError as e:
            assert why in e.message, e.message
    STATE["refresh"] = {"R3"}                                  # pour la suite des essais
    print("5b. messages envoyés dans le tchat")
    assert twitch.is_online(cfg, "ami") is True and twitch.is_online(cfg, "f4gop") is False
    print("5c. chaîne d'un autre compte : en ligne ou non")

    try:
        import cv2  # noqa: F401
        import PySide6  # noqa: F401
    except ImportError:                                # essai de GitHub sans OpenCV ni Qt : 1 à 5 seulement
        srv.shutdown()
        print("6-8. sans OpenCV / PySide6 : fenêtres non essayées ici")
        print("TWITCH OK")
        return

    # 6. Station._twitch_key : messages du journal, réglages enregistrés, jamais d'exception
    from stationlive.core import Station

    class J:
        lines = []

        def write(self, t):
            self.lines.append(t)
    fake = type("S", (), {})()
    fake.cfg = {"stream": {"key": "k", "twitch": {"client_id": CID, "refresh": "R3", "name": "F4GOP"}}}
    fake.journal = J()
    Station._twitch_key(fake)
    fake.cfg["stream"]["twitch"]["refresh"] = "R1"
    Station._twitch_key(fake)
    assert "relue" in J.lines[0] and "expirée" in J.lines[1], J.lines
    print("6. journal :", " / ".join(J.lines))

    # 7. fenêtre de connexion (sans écran) : code affiché, accord, compte rendu
    from PySide6.QtWidgets import QApplication
    from stationlive.ui import TwitchLoginDialog
    app = QApplication.instance() or QApplication([])
    STATE["polls"] = 0
    dlg = TwitchLoginDialog(CID)
    dlg.open_page = lambda: None                        # pas de navigateur pendant l'essai
    shown = []
    from PySide6.QtCore import QTimer
    QTimer.singleShot(1500, lambda: shown.append(dlg.code.text()))
    QTimer.singleShot(15000, dlg.reject)
    ok = dlg.exec()
    assert ok and dlg.result["key"] == "live_123_NOUVELLE" and shown == ["ABCD-EFGH"], (ok, dlg.result, shown)
    print("7. fenêtre : code %s affiché, connecté à %s" % (shown[0], dlg.result["name"]))
    # 8. sans application chez Twitch : page de Twitch + clé copiée (presse-papiers)
    assert twitch.looks_like_key("live_123456789_AbCdEfGhIjKlMnOpQrStUvWx")
    assert not twitch.looks_like_key("https://dashboard.twitch.tv") and not twitch.looks_like_key("live_abc")
    from stationlive.ui import TwitchKeyDialog
    clip = app.clipboard()
    clip.setText("live_999_ANCIENNECLEDEJACOPIEE")              # déjà copiée avant : pas prise
    opened = []
    TwitchKeyDialog.open_page = lambda self: opened.append(1)
    dlg = TwitchKeyDialog()
    seen = []
    QTimer.singleShot(1200, lambda: clip.setText("bonjour"))
    QTimer.singleShot(2000, lambda: seen.append(dlg.state.text()))
    QTimer.singleShot(2500, lambda: clip.setText("live_123456789_AbCdEfGhIjKlMnOpQrStUvWx"))
    QTimer.singleShot(15000, dlg.reject)
    ok = dlg.exec()
    assert ok and dlg.key == "live_123456789_AbCdEfGhIjKlMnOpQrStUvWx" and opened, (ok, dlg.key, opened)
    assert "pas une clé" in seen[0], seen
    print("8. sans application : page ouverte, texte quelconque refusé, clé copiée reçue")

    srv.shutdown()
    import shutil
    shutil.rmtree(os.environ["APPDATA"], ignore_errors=True)
    print("TWITCH OK")


if __name__ == "__main__":
    main()
    sys.stdout.flush()                                  # os._exit ne vide pas la sortie (essais de GitHub)
    os._exit(0)
