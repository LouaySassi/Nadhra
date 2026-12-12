from collections import deque
from math import dist
from statistics import median

from nadhra.config.defaults import FRAME_GAP_MS, STABLE_RADIUS


class Window:
    def __init__(self):
        self.points = deque(maxlen=5)
        self.last = None

    def update(self, now, pt, w, h):
        if self.last is not None and now - self.last > FRAME_GAP_MS:
            self.points.clear()
        self.last = now
        if not (0 <= pt[0] < w and 0 <= pt[1] < h):
            self.points.clear()
            return None, None, False
        self.points.append(pt)
        center = tuple(map(median, zip(*self.points)))
        stable = len(self.points) == 5 and all(
            dist(p, center) <= STABLE_RADIUS for p in self.points
        )
        return int(center[0]), int(center[1]), stable
