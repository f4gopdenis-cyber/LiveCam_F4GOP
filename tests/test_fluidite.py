"""0.21.1 : image fluide : chaque image de la camera passe une fois, dans l'ordre, malgre les petits retards."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from stationlive.cadence import FrameQueue  # noqa: E402


def simulate(cam_fps, out_fps, seconds=60, jitter=0.012):
    """Camera avec des retards au hasard, lue a cadence fixe -> ecarts entre images lues (apres 2 s)."""
    rnd = random.Random(1)
    events = [(n / cam_fps + rnd.random() * jitter, 1, n) for n in range(int(seconds * cam_fps))]
    events += [(0.1 + k / out_fps + rnd.random() * 0.004, 0, None) for k in range(int((seconds - 1) * out_fps))]
    q, seen = FrameQueue(), []
    for t, push, n in sorted(events, key=lambda e: e[0]):
        if push:
            q.push(n)
        else:
            seen.append((t, q.pop(), n))
    ids = [i for t, i, _ in seen if t > 2]
    return [b - a for a, b in zip(ids, ids[1:])]


steps = simulate(30, 30)
assert steps.count(1) >= len(steps) - 3, "30 i/s : images repetees ou sautees %s" % sorted(set(steps))
steps = simulate(29.97, 30)                       # 0,03 i/s de moins : environ une image repetee toutes les 33 s
assert steps.count(1) >= len(steps) - 6, "29,97 i/s"
steps = simulate(15, 30)
assert set(steps) <= {0, 1} and abs(sum(steps) / len(steps) - 0.5) < 0.02, "15 i/s"
steps = simulate(60, 30)
assert min(steps) >= 0 and abs(sum(steps) / len(steps) - 2) < 0.05, "60 i/s"

q = FrameQueue()
assert q.pop() is None
for i in range(10):
    q.push(i)
assert q.pop() == 7                                # jamais plus de 3 images de retard
assert [q.pop() for _ in range(3)] == [8, 9, 9]    # rien de nouveau : la derniere image reste
q.clear()
assert q.pop() is None
print("FLUIDITE OK")
