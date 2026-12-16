"""0.13.0 : puissance et antenne dans le bandeau des postes.
Lecture de la puissance sur les faux postes (Kenwood, Yaesu, Icom, Hamlib, flrig), valeur tapée
quand le poste ne la donne pas, et dessin des pastilles (poste, puissance, antenne, fréquence...)."""
import os
import socketserver
import sys
import threading
import time
import tty
from xmlrpc.server import SimpleXMLRPCServer

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stationlive import cat, rigs  # noqa: E402


def pty_pair():
    m, s = os.openpty()
    tty.setraw(m)
    tty.setraw(s)
    return m, os.ttyname(s)


def serve_text(m, answers):
    buf = b""
    while True:
        buf += os.read(m, 64)
        while b";" in buf:
            c, buf = buf.split(b";", 1)
            a = answers(c.decode())
            if a:
                os.write(m, a.encode())


def kenwood(pc):
    def f(c):
        if c == "IF":
            return "IF" + "00014205000" + "     " + "+0000" + "000" + "00" + "0" + "2" + "0000000;"
        if c.startswith("SM"):
            return "SM00035;"
        if c == "PC" and pc:
            return pc
    return f


def yaesu(c):
    return {"FA": "FA007074000;", "MD0": "MD02;", "SM0": "SM0100;", "TX": "TX0;", "PC": "PC1050;"}.get(c)


def serve_civ(m, addr):
    buf = b""
    while True:
        buf += os.read(m, 64)
        while b"\xfd" in buf:
            fr, buf = buf.split(b"\xfd", 1)
            fr = fr[fr.find(b"\xfe\xfe") + 2:]
            cmd, rest = fr[2], fr[3:]
            head = b"\xfe\xfe" + bytes([0xE0, addr])
            if cmd == 0x03:
                os.write(m, head + b"\x03" + bytes([0x00, 0x50, 0x07, 0x07, 0x00]) + b"\xfd")
            elif cmd == 0x14 and rest[:1] == b"\x0a":
                os.write(m, head + b"\x14\x0a\x01\x28\xfd")              # 128 / 255
            elif cmd in (0x04, 0x15, 0x1C):
                os.write(m, head + b"\xfa\xfd")


class Hamlib(socketserver.StreamRequestHandler):
    def handle(self):
        for line in self.rfile:
            c = line.decode().strip()
            r = {"f": "144300000", "m": "USB\n2400", "l STRENGTH": "-12", "t": "0",
                 "l RFPOWER": "0.250000"}.get(c, "RPRT -1")
            self.wfile.write((r + "\n").encode())


def run(cfg, wait=1.5):
    cfg = dict({"label": "x", "s9_raw": 35, "max_raw": 70, "baud": 38400}, **cfg)
    st = cat.RigState(cfg)
    stop = threading.Event()
    j = cat.Journal()
    j.write = lambda *a: None
    p = rigs.make_poller(cfg, st, j, stop, 150)
    p.start()
    time.sleep(wait)
    stop.set()
    return st.snapshot()


def main():
    # -------------------------------------------------------------- lecture sur le poste
    assert cat.parse_kenwood_power("PC100") == 100 and cat.parse_kenwood_power("PC050L") == 5.0
    assert cat.parse_kenwood_power("PC") is None
    assert cat.fmt_power(100) == "100 W" and cat.fmt_power(5.0) == "5 W" and cat.fmt_power(0.5) == "0.5 W"
    assert cat.fmt_power(None) == "" and cat.fmt_power(0) == ""

    res = {}
    m, port = pty_pair()
    threading.Thread(target=serve_text, args=(m, kenwood("PC150;")), daemon=True).start()
    res["TS-990S"] = run({"brand": "Kenwood", "model": "TS-990S", "port": port, "antenna": "Yagi 3 él."})
    m, port = pty_pair()
    threading.Thread(target=serve_text, args=(m, kenwood(None)), daemon=True).start()
    res["TS-890 sans PC"] = run({"brand": "Kenwood", "model": "TS-890S", "port": port, "power": 80})
    m, port = pty_pair()
    threading.Thread(target=serve_text, args=(m, kenwood("PC100;")), daemon=True).start()
    res["TS-890 tapée"] = run({"brand": "Kenwood", "model": "TS-890S", "port": port, "power_auto": False,
                               "power": 25})
    m, port = pty_pair()
    threading.Thread(target=serve_text, args=(m, yaesu), daemon=True).start()
    res["FTDX-101D"] = run({"brand": "Yaesu", "model": "FTDX-101D", "port": port})
    m, port = pty_pair()
    threading.Thread(target=serve_civ, args=(m, 0x94), daemon=True).start()
    res["IC-7300"] = run({"brand": "Icom", "model": "IC-7300", "port": port, "civ": "", "power_max": 100}, 2.5)
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Hamlib)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    res["Hamlib"] = run({"brand": rigs.SERVERS_BRAND, "model": "Hamlib rigctld (déjà lancé)", "host": "127.0.0.1",
                         "tcp": srv.server_address[1], "power_max": 200})
    x = SimpleXMLRPCServer(("127.0.0.1", 0), logRequests=False, allow_none=True)
    x.register_function(lambda: "2.0", "main.get_version")
    x.register_function(lambda: "3573000", "rig.get_vfo")
    x.register_function(lambda: 10, "rig.get_power")
    threading.Thread(target=x.serve_forever, daemon=True).start()
    res["flrig"] = run({"brand": rigs.SERVERS_BRAND, "model": "flrig", "host": "127.0.0.1",
                        "tcp": x.server_address[1]})
    attendu = {"TS-990S": (150, "Yagi 3 él."), "TS-890 sans PC": (80, ""), "TS-890 tapée": (25, ""),
               "FTDX-101D": (50, ""), "IC-7300": (50.2, ""), "Hamlib": (50, ""), "flrig": (10, "")}
    ok = True
    for k, (pw, ant) in attendu.items():
        r = res[k]
        good = r["connected"] and r["power"] == pw and r["antenna"] == ant
        print("%-15s en ligne=%-5s puissance=%-6s antenne=%r" % (k, r["connected"], r["power"], r["antenna"]))
        ok &= good
    assert ok, "lecture de la puissance"
    print("1. puissance lue sur le poste (Kenwood, Yaesu, Icom, Hamlib, flrig), sinon celle tapée")

    # -------------------------------------------------------------- dessin
    try:
        import numpy as np
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print("Qt absent (%s) : dessin non essayé" % e)
        print("PUISSANCE ANTENNE OK")
        return
    QApplication.instance() or QApplication([])
    from stationlive.overlay import OverlayRenderer

    def rig(**k):
        return dict(dict(label="TS-890", connected=True, tx=False, freq=7074000, mode="USB", segments=5,
                         s_text="S5", power=None, antenna=""), **k)

    W, H = 1920, 1080
    ov = OverlayRenderer(W, H)

    def band(rows):
        p = ov.render({"rigs": rows, "callsign": "F4GOP", "locator": "IN98QR", "active": 0})[0]
        return p.src[:, :, ::-1].astype(np.int32)              # BGR -> RGB (premultiplie)

    plain = band([rig()])
    rx = band([rig(power=100, antenna="Dipôle 40 m")])
    tx = band([rig(power=100, antenna="Dipôle 40 m", tx=True)])
    zone = slice(int(338 + 180 + 24), int(338 + 180 + 24 + 110))      # colonne de la pastille puissance
    orange = (rx[:, zone, 0] > 150) & (rx[:, zone, 1] > 80) & (rx[:, zone, 2] < 60)
    red = (tx[:, zone, 0] > 200) & (tx[:, zone, 1] < 90)
    assert orange.sum() > 100, orange.sum()
    assert red.sum() > 1000, red.sum()
    assert not np.array_equal(plain, rx)
    # sans puissance ni antenne : bandeau d'avant, identique
    assert np.array_equal(plain, band([rig(power=None, antenna="")]))
    # avec les pastilles, la fréquence se décale vers la droite (le S-mètre raccourcit)
    def first_bright_col(img, x0):
        cols = np.where((img[10:, x0:, :3].max(axis=2) > 200).any(axis=0))[0]
        return x0 + cols[0]
    assert first_bright_col(rx, 900) > first_bright_col(plain, 900)
    # antenne trop longue : coupée avec « … », pas de débordement sur la fréquence
    band([rig(power=1000, antenna="Antenne verticale multibande très très longue")])
    print("2. pastilles puissance (orange, rouge en émission) et antenne ; bandeau d'avant sans elles")
    print("PUISSANCE ANTENNE OK")


main()
sys.stdout.flush()
os._exit(0)
