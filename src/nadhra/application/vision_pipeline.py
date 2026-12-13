from nadhra.domain.ports import Publish
from nadhra.vision.gaze_tracking import pixels
from nadhra.vision.stabilization import Window


def run(frames, gesture, size, head, mouth, emit: Publish, preview=None, blocked=lambda: False):
    w, h = size
    window = Window()
    flash = 0
    try:
        for now, pt, jaw in frames:
            x, y, stable = window.update(now, pixels(pt, w, h, head), w, h)
            inhibited = blocked()
            if inhibited:
                gesture.reset()
            selected = mouth and not inhibited and gesture.update(now, jaw, stable, (x, y))
            if mouth and gesture.anchor is not None:
                x, y = gesture.anchor
                stable = True
            progress = (
                max(0.01, (now - gesture.start) / gesture.duration)
                if mouth and gesture.start is not None
                else 0
            )
            emit("gaze", capture_ms=now, x=x, y=y, stable=stable, width=w, height=h, hold=progress)
            if selected:
                emit(
                    "gesture",
                    source="head",
                    gesture="mouth_hold",
                    intent="select",
                    x=x,
                    y=y,
                    capture_ms=now,
                )
                flash = now + 700
            if preview and preview.show(
                w, h, x, y, stable, head, mouth and not inhibited, jaw, gesture, now, flash
            ):
                return
    finally:
        frames.close()
        if preview:
            preview.close()
        emit("reset", source="gaze")
