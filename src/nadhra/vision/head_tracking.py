import math


def axis(offset, sensitivity):
    # Keep fine movements near center, accelerate toward the edges.
    d = offset * sensitivity
    return min(1.0, max(0.0, 0.5 + d * (1 + 1.5 * abs(d))))


def move(pos, origin, nose, sensitivity):
    target = (
        axis((origin[0] - nose[0]) * 4.3, sensitivity),
        axis((nose[1] - origin[1]) * 5.1, sensitivity),
    )
    if pos is None:
        pos = target
    elif math.dist(pos, target) > 0.012:
        pos = tuple(a + 0.32 * (b - a) for a, b in zip(pos, target))
    # The dead zone must not prevent reaching the last few pixels.
    pos = tuple(b if b in (0.0, 1.0) and abs(a - b) < 0.013 else a for a, b in zip(pos, target))
    return pos
