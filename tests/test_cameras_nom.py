"""0.8.2 : webcams retrouvées par leur nom quand Windows les renumérote."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stationlive.devices import resolve_cameras  # noqa: E402


class J:
    def __init__(self):
        self.lines = []

    def write(self, t):
        self.lines.append(t)


def cams(*pairs):
    return [{"name": "Caméra %d" % (i + 1), "source": s, "device_name": n} for i, (s, n) in enumerate(pairs)]


def main():
    # 1. une 3e webcam branchée : les numéros changent (C920 passe de 1 à 2)
    c = cams(("0", "Logitech BRIO"), ("1", "HD Pro Webcam C920"), ("2", "USB2.0 HD UVC WebCam"))
    j = J()
    found = [(0, "Logitech BRIO"), (1, "USB2.0 HD UVC WebCam"), (2, "HD Pro Webcam C920")]
    assert resolve_cameras(c, j, found)
    assert [x["source"] for x in c] == ["0", "2", "1"], c
    assert any("retrouvée sur le numéro 2" in l for l in j.lines), j.lines
    print("1. renumérotation : chaque caméra retrouvée par son nom", [x["source"] for x in c])

    # 2. deux webcams identiques : chacune garde un numéro différent
    c = cams(("0", "HD Webcam"), ("1", "HD Webcam"))
    assert not resolve_cameras(c, J(), [(0, "HD Webcam"), (1, "HD Webcam")])
    c = cams(("1", "HD Webcam"), ("2", "HD Webcam"))
    resolve_cameras(c, J(), [(0, "HD Webcam"), (1, "HD Webcam")])
    assert sorted(x["source"] for x in c) == ["0", "1"], c
    print("2. deux webcams identiques : numéros différents")

    # 3. anciens réglages sans nom : le nom actuel est retenu ; caméra IP et « test » non touchées
    c = [{"name": "Caméra 1", "source": "0"}, {"name": "Caméra 2", "source": "rtsp://cam"},
         {"name": "Caméra 3", "source": "test"}]
    assert resolve_cameras(c, J(), [(0, "Logitech BRIO")])
    assert c[0]["device_name"] == "Logitech BRIO" and c[1]["source"] == "rtsp://cam" and "device_name" not in c[1]
    print("3. anciens réglages : nom retenu ; caméras IP et mire non touchées")

    # 4. webcam débranchée : le journal le dit, le numéro ne change pas
    c = cams(("1", "HD Pro Webcam C920"))
    j = J()
    resolve_cameras(c, j, [(0, "Logitech BRIO")])
    assert c[0]["source"] == "1" and any("introuvable" in l for l in j.lines)
    print("4. webcam débranchée : signalée")
    print("CAMERAS NOM OK")


if __name__ == "__main__":
    main()
