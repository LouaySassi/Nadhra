from statistics import median


class Neutral:
    def __init__(self):
        self.samples = []
        self.origin = None

    def observe(self, nose):
        self.samples.append(nose)
        # A rolling window lets a moving user settle before we lock the origin.
        self.samples = self.samples[-16:]
        if len(self.samples) < 16:
            return
        axes = list(zip(*self.samples))
        if all(max(axis) - min(axis) <= 0.014 for axis in axes):
            self.origin = tuple(map(median, axes))
