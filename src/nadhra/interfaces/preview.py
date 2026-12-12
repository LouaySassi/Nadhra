import cv2
import numpy as np


def show(w, h, x, y, stable, head, mouth, jaw, gesture, now, flash, status=None):
    if not getattr(show, "opened", False):
        cv2.namedWindow("Nadhra", cv2.WINDOW_NORMAL)
        cv2.setWindowProperty("Nadhra", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        show.opened = True
    img = np.full((h, w, 3), 35, np.uint8)
    for i in (1, 3, 5):
        for j in (1, 3, 5):
            cv2.circle(img, (w * i // 6, h * j // 6), 55, (150, 150, 150), 2)
    if x is not None:
        cv2.circle(img, (x, y), 13, (50, 220, 80) if stable else (20, 150, 255), -1)
    if head:
        label = "Face camera and stay centered" if x is None else "Head pointer"
        if mouth and x is not None:
            label = "SELECT" if now < flash else f"Jaw {jaw:.2f} | open to 0.30"
            if gesture.start is not None:
                angle = int(360 * (now - gesture.start) / gesture.duration)
                cv2.ellipse(img, (x, y), (24, 24), 0, -90, angle - 90, (60, 230, 255), 5)
            elif not gesture.armed and now >= flash:
                label = f"Close mouth to reset | Jaw {jaw:.2f}"
        cv2.putText(img, label, (30, 55), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
    if status:
        cv2.putText(
            img,
            status,
            (30, h - 32),
            cv2.FONT_HERSHEY_SIMPLEX,
            min(0.75, w / 1450),
            (150, 230, 215),
            2,
            cv2.LINE_AA,
        )
    cv2.imshow("Nadhra", img)
    return (
        cv2.waitKey(1) & 255 in (27, 113)
        or cv2.getWindowProperty("Nadhra", cv2.WND_PROP_VISIBLE) < 1
    )


def close():
    show.opened = False
    cv2.destroyAllWindows()
