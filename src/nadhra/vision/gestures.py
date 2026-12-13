import math

from nadhra.config.defaults import HOLD_MS


class Hold:
    duration = HOLD_MS
    target_age_ms = 140

    def moved_away(self, point):
        # Opening the jaw can tilt the head vertically. Keep the original
        # click location and reject sideways movement or a large head turn.
        dx = point[0] - self.anchor[0]
        dy = point[1] - self.anchor[1]
        return math.hypot(dx / 125, dy / 220) > 1

    def __init__(self):
        self.reset()

    def reset(self):
        self.armed = False
        self.start = None
        self.anchor = None
        self.previous = None
        self.previous_at = None
        self.locked_at = None

    def update(self, now, jaw, stable, point):
        if point[0] is None:
            self.reset()
            return False
        if jaw < 0.16:
            self.armed = True
            self.anchor = self.start = self.locked_at = None
        if self.anchor is None and jaw < 0.19 and stable:
            self.previous = point
            self.previous_at = now
        if not self.armed:
            if self.anchor is not None and (
                now - self.locked_at > 1800 or self.moved_away(point)
            ):
                self.anchor = None
            return False
        if self.anchor is None:
            if jaw < 0.19:
                return False
            if self.previous is None or now - self.previous_at > self.target_age_ms:
                self.armed = False
                return False
            self.anchor = self.previous
            self.locked_at = now
        if self.moved_away(point) or now - self.locked_at > 1500:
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
