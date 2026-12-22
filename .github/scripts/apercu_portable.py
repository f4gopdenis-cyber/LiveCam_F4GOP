"""Capture de la fenetre comme sur un PC portable (1920 x 1080, Windows a 150 %) : langue, nombre de postes, dossier."""
import json
import os
import sys
import tempfile
import time

lang, nb, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = os.environ["XDG_CONFIG_HOME"] = tmp
os.environ["QT_SCALE_FACTOR"] = "1.5"
os.makedirs(os.path.join(tmp, "LiveCamF4GOP"))
with open(os.path.join(tmp, "LiveCamF4GOP", "config.json"), "w", encoding="utf-8") as f:
    json.dump({"language": lang, "check_updates": False}, f)
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, ROOT)
import cv2  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from stationlive import i18n  # noqa: E402
i18n.setup()
from stationlive import cat, config, sources  # noqa: E402

photo = cv2.imread(os.path.join(ROOT, "docs", "images", "principal_deux_cameras.jpg"))[245:494, 449:892]
photo = cv2.resize(photo, (1280, 720), interpolation=cv2.INTER_CUBIC)


def photo_run(self):
    while not self.stop_event.is_set():
        self.publish(photo.copy())
        self.stop_event.wait(1 / 15)


sources.TestSource.run = photo_run
app = QApplication([])
from stationlive.ui import MainWindow  # noqa: E402
MainWindow.offer_ffmpeg = lambda self: None
cfg = config.load_config()
cfg.update(demo_rigs=True, scene="camera", active_cameras=[0])
cfg["cameras"][0]["source"] = "test"
cfg["screen"]["enabled"] = False
cfg["weather"]["enabled"] = False
cfg["rigs"] = cfg["rigs"][:nb]
win = MainWindow(cfg, cat.Journal())
win.start_size()
win.show()


def wait(sec):
    t0 = time.time()
    while time.time() - t0 < sec:
        app.processEvents()
        time.sleep(0.02)


wait(4)
g = win.screen().availableGeometry()
print(lang, nb, "poste(s) style", app.style().objectName(), "ecran", g.width(), g.height(), "fenetre", win.width(),
      win.height(), "compact", win.compact, "cadran", win.rig_panel.meter_h,
      "defilement", win.controls.verticalScrollBar().maximum(), flush=True)
win.grab().save(os.path.join(out, "%s_%d_poste.png" % (lang, nb)))
os._exit(0)
