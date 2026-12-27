# -*- coding: utf-8 -*-
"""0.21.1 : passage des images d'un fil a l'autre sans saccade.

La camera, la composition et la diffusion tournent chacune a leur rythme. En prenant seulement « la
derniere image », un retard de quelques millisecondes suffit pour montrer une image deux fois puis
sauter la suivante. Ici, une tres courte file d'attente absorbe ces petits retards."""
import threading
from collections import deque


class FrameQueue:
    MAX = 3            # images gardees au plus (au-dela, les plus anciennes sont jetees)
    CALM = 60          # sorties de suite avec au moins 2 images d'avance avant d'en jeter une

    def __init__(self):
        self.lock = threading.Lock()
        self.items = deque(maxlen=self.MAX)
        self.last = None
        self.ahead = 0

    def push(self, item):
        with self.lock:
            self.items.append(item)

    def pop(self):
        """Image suivante, ou la meme que la fois precedente s'il n'y en a pas de nouvelle."""
        with self.lock:
            if self.items:
                self.last = self.items.popleft()
            self.ahead = self.ahead + 1 if len(self.items) >= 2 else 0
            if self.ahead >= self.CALM:          # retard inutile : on se rapproche du direct
                self.items.popleft()
                self.ahead = 0
            return self.last

    def clear(self):
        with self.lock:
            self.items.clear()
            self.last = None
            self.ahead = 0
