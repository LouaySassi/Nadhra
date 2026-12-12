from collections import deque

from nadhra.config.defaults import MAX_SPEECH_MS, SILENCE_MS


class Segment:
    def __init__(self):
        self.pre = deque(maxlen=10)
        self.streak = 0
        self.start = self.last = None

    def begin(self, block, active, now):
        self.pre.append(block)
        self.streak = self.streak + 1 if active else 0
        if self.streak < 3:
            return None
        self.start = self.last = now - 90
        return b"".join(self.pre)

    def state(self, now, active):
        if active:
            self.last = now
        if now - self.start > MAX_SPEECH_MS:
            return "reset"
        if now - self.last >= SILENCE_MS:
            return "finish"
        return "listening"
