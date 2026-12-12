from statistics import median


class Neutral:
    def __init__(self):
        self.samples = []
        self.origin = None

    def observe(self, nose):
        self.samples.append(nose)
        if len(self.samples) == 20:
            self.origin = tuple(map(median, zip(*self.samples)))
