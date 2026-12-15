"""0.8.1 : webcam qui s'ouvre mais ne donne aucune image en 1280x720 (prise USB saturée) :
LiveCam repasse tout seul en 640x480 15 i/s, et le journal donne le format (MJPG)."""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np  # noqa: E402
from stationlive import sources  # noqa: E402

cv2 = sources.cv2


class FakeCap:
    opened_sizes = []

    def __init__(self, *a):
        self.p = {cv2.CAP_PROP_FRAME_WIDTH: 640, cv2.CAP_PROP_FRAME_HEIGHT: 480,
                  cv2.CAP_PROP_FOURCC: 0}

    def set(self, k, v):
        if k == cv2.CAP_PROP_FOURCC and self.p.get("fourcc_set"):
            self.p[k] = v                     # la 1re demande MJPG est « oubliée » (comme DirectShow)
        elif k == cv2.CAP_PROP_FOURCC:
            self.p["fourcc_set"] = True
        else:
            self.p[k] = v
        return True

    def get(self, k):
        return self.p.get(k, 0)

    def isOpened(self):
        FakeCap.opened_sizes.append((int(self.p[cv2.CAP_PROP_FRAME_WIDTH]), int(self.p[cv2.CAP_PROP_FRAME_HEIGHT])))
        return True

    def read(self):
        time.sleep(0.03)
        if self.p[cv2.CAP_PROP_FRAME_WIDTH] > 640:       # trop gros pour la prise USB : rien
            return False, None
        return True, np.zeros((480, 640, 3), np.uint8)

    def release(self):
        pass


def main():
    sources.cv2.VideoCapture = FakeCap
    lines = []
    j = type("J", (), {"write": lambda self, t: lines.append(t)})()
    cam = sources.CameraSource({"name": "Caméra 3", "source": "2", "width": 1280, "height": 720, "fps": 30,
                                "mirror": False}, j)
    t = threading.Thread(target=cam.run, daemon=True)
    t.start()
    time.sleep(8)
    cam.stop_event.set()
    t.join(3)
    print("\n".join(lines))
    assert FakeCap.opened_sizes[:2] == [(1280, 720), (640, 480)], FakeCap.opened_sizes
    assert any("MJPG" in l for l in lines) and any("640x480" in l and "USB" in l for l in lines), lines
    assert cam.read() is not None
    print("CAMERAS USB OK")


if __name__ == "__main__":
    main()
