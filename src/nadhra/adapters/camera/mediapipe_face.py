from nadhra.config.defaults import FRAME_GAP_MS
from nadhra.config.settings import ROOT
from nadhra.domain.types import Frame
from nadhra.vision.calibration import Neutral
from nadhra.vision.head_tracking import move

from .opencv_camera import camera


def detector():
    from mediapipe.tasks.python import BaseOptions, vision

    return vision.FaceLandmarker.create_from_options(
        vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ROOT / "models/face.task")),
            running_mode=vision.RunningMode.VIDEO,
            output_face_blendshapes=True,
        )
    )


def track(device, clock, gesture, sensitivity=lambda: 1.0, centering=lambda active: None):
    import cv2
    import mediapipe as mp

    neutral = Neutral()
    pos = None
    prev = -1
    settling = False
    with detector() as model, camera(device) as cap:
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            now = max(prev + 1, clock())
            image = mp.Image(
                image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            )
            result = model.detect_for_video(image, now)
            if now - prev > FRAME_GAP_MS or not result.face_landmarks:
                pos = None
                neutral.samples.clear()
                gesture.reset()
            prev = now
            if not result.face_landmarks:
                if settling:
                    centering(False)
                settling = False
                yield Frame(now, None)
                continue
            nose = result.face_landmarks[0][1]
            if neutral.origin is None:
                if not settling:
                    centering(True)
                    settling = True
                neutral.observe((nose.x, nose.y))
                if neutral.origin is None:
                    yield Frame(now, None)
                    continue
                # The first centered frame must carry the actual jaw score.
                # A synthetic zero would arm clicks on an already-open mouth.
                pos = (0.5, 0.5)
                settling = False
            else:
                pos = move(pos, neutral.origin, (nose.x, nose.y), sensitivity())
            jaw = next(
                (c.score for c in result.face_blendshapes[0] if c.category_name == "jawOpen"), 0
            )
            yield Frame(now, pos, jaw)
