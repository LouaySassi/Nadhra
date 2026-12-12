import math

from nadhra.config.defaults import HOLD_MS


class Hold:
    duration = HOLD_MS

    def __init__(self):
        self.reset()

    def reset(self):
        self.armed = False
        self.start = None
        self.anchor = None
        self.previous = None
        self.locked_at = None

    def update(self, now, jaw, stable, point):
        if point[0] is None:
            self.reset()
            return False
        if jaw < 0.14:
            self.armed = True
            self.anchor = self.start = self.locked_at = None
        if self.anchor is None and jaw < 0.19:
            self.previous = point if stable else None
        if not self.armed:
            if self.anchor is not None and (
                now - self.locked_at > 1800 or math.dist(self.anchor, point) > 125
            ):
                self.anchor = None
            return False
        if self.anchor is None:
            if jaw < 0.19:
                return False
            if self.previous is None:
                self.armed = False
                return False
            self.anchor = self.previous
            self.locked_at = now
        if math.dist(self.anchor, point) > 125 or now - self.locked_at > 1500:
            self.reset()
            return False
        if jaw < 0.23:
            self.start = None
            return False
        if self.start is None:
            if jaw < 0.30:
                return False
            self.start = now
        if now - self.start >= self.duration:
            self.armed = False
            self.start = None
            return True
        return False
