# Faux postes de chaque famille (pseudo-terminaux et serveurs locaux) : verifie la lecture CAT
import os, sys, tty, threading, time, socket, socketserver
from xmlrpc.server import SimpleXMLRPCServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stationlive import cat, rigs

def pty_pair():
    m, s = os.openpty(); tty.setraw(m); tty.setraw(s); return m, os.ttyname(s)

def serve_text(m, answers):           # protocoles texte termines par ';'
    buf = b""
    while True:
        buf += os.read(m, 64)
        while b";" in buf:
            c, buf = buf.split(b";", 1)
            a = answers(c.decode())
            if a: os.write(m, a.encode())

def kenwood_answers(tx, mode, sm_prefix, sm_val):
    def f(c):
        if c == "IF":
            return "IF" + "00014205000" + "     " + "+0000" + "000" + "00" + tx + mode + "0000000;"
        if c.startswith("SM"):
            return "%s%04d;" % (sm_prefix, sm_val)
    return f

def yaesu_answers(c):
    return {"FA": "FA007074000;", "MD0": "MD0C;", "SM0": "SM0130;", "TX": "TX2;"}.get(c)

def serve_yaesu_old(m):
    while True:
        c = os.read(m, 5)
        if len(c) < 5: continue
        op = c[4]
        if op == 0x03: os.write(m, bytes([0x01, 0x42, 0x50, 0x00, 0x01]))   # 14.250.00 MHz USB
        elif op == 0xE7: os.write(m, bytes([0x07]))                          # S7
        elif op == 0xF7: os.write(m, bytes([0xFF]))                          # reception

def serve_civ(m, addr):
    buf = b""
    while True:
        buf += os.read(m, 64)
        while b"\xfd" in buf:
            fr, buf = buf.split(b"\xfd", 1)
            fr = fr[fr.find(b"\xfe\xfe") + 2:]
            os.write(m, b"\xfe\xfe" + fr + b"\xfd")                           # echo du bus CI-V
            to, frm, cmd, rest = fr[0], fr[1], fr[2], fr[3:]
            if to != addr: continue
            head = b"\xfe\xfe" + bytes([0xE0, addr])
            if cmd == 0x03: os.write(m, head + b"\x03" + bytes([0x00, 0x50, 0x07, 0x07, 0x00]) + b"\xfd")  # 7.075.000
            elif cmd == 0x04: os.write(m, head + b"\x04\x00\x01\xfd")                                        # LSB
            elif cmd == 0x15: os.write(m, head + b"\x15\x02\x01\x50\xfd")                                    # 150
            elif cmd == 0x1C: os.write(m, head + b"\x1c\x00\x01\xfd")                                        # emission

class Hamlib(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            c = line.decode().strip()
            r = {"f": "144300000", "m": "USB\n2400", "l STRENGTH": "-12", "t": "0"}.get(c, "RPRT -1")
            self.wfile.write((r + "\n").encode())

def run(label, cfg):
    st = cat.RigState(dict(cfg, label=label, s9_raw=cfg.get("s9", 35), max_raw=cfg.get("max", 70)))
    stop = threading.Event()
    j = cat.Journal(); j.write = lambda *a: None
    p = rigs.make_poller(dict(cfg, label=label), st, j, stop, 150)
    p.start(); time.sleep(1.6); stop.set()
    r = st.snapshot()
    print("%-22s %-11s en ligne=%-5s %12s  %-7s %-6s TX=%s" % (label, type(p).__name__, r["connected"],
          "{:,}".format(r["freq"]).replace(",", "."), r["mode"], r["s_text"], r["tx"]))
    return r

res = {}
m, port = pty_pair(); threading.Thread(target=serve_text, args=(m, kenwood_answers("0", "2", "SM0", 35)), daemon=True).start()
res["ts990"] = run("Kenwood TS-990S", {"brand": "Kenwood", "model": "TS-990S", "port": port, "baud": 115200, "s9": 35, "max": 70})
m, port = pty_pair(); threading.Thread(target=serve_text, args=(m, kenwood_answers("1", "2", "SM", 47)), daemon=True).start()
res["ts890"] = run("Kenwood TS-890", {"brand": "Kenwood", "model": "TS-890", "port": port, "baud": 115200, "s9": 35, "max": 70})
m, port = pty_pair(); threading.Thread(target=serve_text, args=(m, kenwood_answers("0", "6", "SM", 9)), daemon=True).start()
res["k3"] = run("Elecraft K3", {"brand": "Elecraft", "model": "K3 / K3S", "port": port, "baud": 38400, "s9": 9, "max": 15})
m, port = pty_pair(); threading.Thread(target=serve_text, args=(m, yaesu_answers), daemon=True).start()
res["ftdx10"] = run("Yaesu FTDX10", {"brand": "Yaesu", "model": "FTDX10", "port": port, "baud": 38400, "s9": 130, "max": 255})
m, port = pty_pair(); threading.Thread(target=serve_yaesu_old, args=(m,), daemon=True).start()
res["ft817"] = run("Yaesu FT-817", {"brand": "Yaesu", "model": "FT-817 / FT-818", "port": port, "baud": 4800, "s9": 9, "max": 15})
m, port = pty_pair(); threading.Thread(target=serve_civ, args=(m, 0x94), daemon=True).start()
res["ic7300"] = run("Icom IC-7300 (echo)", {"brand": "Icom", "model": "IC-7300", "port": port, "baud": 19200, "civ": "", "s9": 120, "max": 241})
srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Hamlib); threading.Thread(target=srv.serve_forever, daemon=True).start()
res["hamlib"] = run("Hamlib rigctld", {"brand": "Autres (Hamlib / flrig)", "model": "Hamlib (rigctld)", "host": "127.0.0.1",
                                        "tcp": srv.server_address[1], "s9": 54, "max": 114})
x = SimpleXMLRPCServer(("127.0.0.1", 0), logRequests=False, allow_none=True)
x.register_function(lambda: "2.0", "main.get_version"); x.register_function(lambda: "3573000", "rig.get_vfo")
x.register_function(lambda: "USB-D", "rig.get_mode"); x.register_function(lambda: 50, "rig.get_smeter"); x.register_function(lambda: 1, "rig.get_ptt")
threading.Thread(target=x.serve_forever, daemon=True).start()
res["flrig"] = run("flrig", {"brand": "Autres (Hamlib / flrig)", "model": "flrig", "host": "127.0.0.1", "tcp": x.server_address[1], "s9": 50, "max": 100})

# Hamlib automatique : Station Live lance lui-meme rigctld (ici le faux, qui renvoie 21.074.000 + n° de modele)
rigs.HamlibAutoPoller.rigctld_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faux_rigctld.py")
res["tentec"] = run("Ten-Tec TT-599 (auto)", {"brand": "Ten-Tec", "model": "TT-599 Eagle", "port": "COM9", "baud": 38400, "s9": 54, "max": 114})
res["ts990h"] = run("TS-990S force Hamlib", {"brand": "Kenwood", "model": "TS-990S", "force_hamlib": True, "port": "COM3", "baud": 115200, "s9": 54, "max": 114})
time.sleep(4)
import subprocess
restes = subprocess.run(["pgrep", "-f", "faux_rigctld"], capture_output=True, text=True).stdout.split()
print("rigctld encore lances apres l'arret :", len(restes))

attendu = {"ts990": (14205000, "USB", "S9", False), "ts890": (14205000, "USB", None, True), "k3": (14205000, "DATA", "S9", False),
           "ftdx10": (7074000, "DATA-U", "S9", True), "ft817": (14250000, "USB", "S7", False), "ic7300": (7075000, "LSB", None, True),
           "hamlib": (144300000, "USB", "S7", False), "flrig": (3573000, "USB-D", None, True),
           "tentec": (21074000 + 16013, "PKTUSB", "S9+10", True), "ts990h": (21074000 + 2039, "PKTUSB", "S9+10", True)}
ok = True
for k, (f, mo, s, tx) in attendu.items():
    r = res[k]; good = r["connected"] and r["freq"] == f and r["mode"] == mo and r["tx"] == tx and (s is None or r["s_text"] == s)
    ok &= good
    if not good: print("  ECHEC", k, r)
print("TOUS LES POSTES OK" if ok else "IL Y A DES ECHECS")
