"""0.7.3 : TS-990S comme le vrai (doc Kenwood) : IF sans état émission (P8 toujours 0), émission
annoncée par Auto Information (TX0; / RX;) après AI2; ; et un Kenwood qui refuse IF; (lecture FA; MD; TQ;).
Linux seulement (pseudo-terminaux)."""
import os
import sys
import threading
import time
import tty

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stationlive import cat, rigs  # noqa: E402


def pty_pair():
    m, s = os.openpty()
    tty.setraw(m)
    tty.setraw(s)
    return m, os.ttyname(s)


class FakeTS990:
    def __init__(self, m, refuse_if=False, md_cmd="MD0"):
        self.m, self.refuse_if, self.md_cmd = m, refuse_if, md_cmd
        self.ai = False
        self.seen = []
        self.tx = False
        threading.Thread(target=self.serve, daemon=True).start()

    def put(self, s):
        os.write(self.m, s.encode())

    def serve(self):
        buf = b""
        while True:
            try:
                buf += os.read(self.m, 64)
            except OSError:
                return
            while b";" in buf:
                c, buf = buf.split(b";", 1)
                c = c.decode()
                self.seen.append(c)
                if c == "IF":
                    if self.refuse_if:
                        self.put("?;")
                    else:          # P8 toujours 0 sur le TS-990S, même en émission
                        self.put("IF" + "00007074000" + "     " + "+0000" + "000" + "00" + "0" + "D" + "0000000;")
                elif c == "FA":
                    self.put("FA00014074000;")
                elif c == self.md_cmd:
                    self.put(self.md_cmd + "2;")
                elif c == "TQ":
                    self.put("TQ%d;" % self.tx)
                elif c.startswith("SM"):
                    self.put("%s0035;" % c)
                elif c == "AI2":
                    self.ai = True
                elif c == "AI0":
                    self.ai = False
                else:
                    self.put("?;")

    def ptt(self, on):
        self.tx = on
        if self.ai:
            self.put("TX0;" if on else "RX;")


def poller(model, port):
    cfg = {"brand": "Kenwood", "model": model, "port": port, "baud": 115200, "label": model}
    st = cat.RigState(dict(cfg, s9_raw=35, max_raw=70))
    stop = threading.Event()
    lines = []
    j = cat.Journal()
    j.write = lambda t: lines.append(t)
    p = rigs.make_poller(cfg, st, j, stop, 120, debug=True)
    p.start()
    return st, stop, p, lines


def main():
    # 1. TS-990S : ON AIR par Auto Information
    m, port = pty_pair()
    rig = FakeTS990(m)
    st, stop, p, lines = poller("TS-990S", port)
    time.sleep(1.0)
    s = st.snapshot()
    assert s["connected"] and s["freq"] == 7074000 and s["mode"] == "USB-D" and not s["tx"], s
    assert rig.ai, "AI2; non envoyé"
    rig.ptt(True)
    time.sleep(0.6)
    assert st.snapshot()["tx"], "ON AIR attendu (TX0;)"
    time.sleep(0.6)                                   # les IF; suivants (P8 = 0) ne l'éteignent pas
    assert st.snapshot()["tx"], "ON AIR éteint à tort par IF;"
    rig.ptt(False)
    time.sleep(0.6)
    assert not st.snapshot()["tx"], "fin d'émission attendue (RX;)"
    stop.set()
    p.join(2)
    time.sleep(0.3)
    assert rig.seen[-1] == "AI0", rig.seen[-5:]
    assert any(l.endswith("-> IF;") for l in lines) and any("<- IF" in l for l in lines)
    print("1. TS-990S : en ligne 7.074.000 USB-D, ON AIR par TX0; / RX;, IF; ne l'éteint pas, AI0; à la fin")

    # 2. Kenwood qui refuse IF; : lecture par FA; / MD; / TQ;
    m, port = pty_pair()
    rig = FakeTS990(m, refuse_if=True, md_cmd="MD")
    st, stop, p, lines = poller("TS-890S", port)
    time.sleep(1.2)
    s = st.snapshot()
    assert s["connected"] and s["freq"] == 14074000 and s["mode"] == "USB", s
    rig.tx = True
    time.sleep(0.8)
    assert st.snapshot()["tx"], "ON AIR attendu (TQ1;)"
    stop.set()
    assert any("FA; / MD;" in l for l in lines), lines[:8]
    print("2. poste qui refuse IF; : en ligne par FA; / MD;, émission par TQ;")
    print("TS-990 OK")


if __name__ == "__main__":
    main()
