def pixels(pt, width, height, normalized):
    if pt is None:
        return (-1, -1)
    if normalized:
        return pt[0] * (width - 1), pt[1] * (height - 1)
    return pt
