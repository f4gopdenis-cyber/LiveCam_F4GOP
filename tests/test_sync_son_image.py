# Essai de synchronisation : flash blanc + bip chaque seconde, enregistres dans /tmp/sync.mkv
import sys, time, math
import os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication(["x", "-platform", "offscreen"])
import numpy as np
from stationlive import config, cat, core, audio, sources
# flash blanc et bip pendant les 100 premieres ms de chaque seconde (horloge murale)
orig_run = sources.TestSource.run
def run(self):
    while not self.stop_event.is_set():
        on = (time.time() % 1) < 0.1
        self.publish(np.full((720,1280,3), 255 if on else 0, np.uint8)); self.stop_event.wait(1/60)
sources.TestSource.run = run
orig_pull = audio.Channel.pull
def pull(self, n):
    t0 = time.time()
    t = t0 + np.arange(n)/48000
    on = (t % 1) < 0.1
    v = (0.5*np.sin(2*np.pi*1000*t)*on).astype(np.float32)
    return np.repeat(v[:,None],2,1)
audio.Channel.pull = pull
cfg = config.load_config(); cfg["demo_rigs"]=True; cfg["cameras"][0]["source"]="test"
cfg["screen"]["enabled"]=False; cfg["stream"]["audio_delay_ms"]=67; cfg["scene"]="camera"; cfg["rigs"][0]["enabled"]=cfg["rigs"][1]["enabled"]=False
s = core.Station(cfg, cat.Journal()); s.start(); time.sleep(1)
s.go_live(target="/tmp/sync.mkv"); time.sleep(15); s.stop(); time.sleep(1)
