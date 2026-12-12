import os

from nadhra.config.settings import ROOT
from nadhra.domain.types import Frame


def estimator():
    os.environ["EYETRAX_FACE_LANDMARKER_MODEL"] = str(ROOT / "models/face.task")
    from eyetrax import GazeEstimator

    return GazeEstimator()


def eye_frames(device, clock, saved=False):
    import numpy as np
    from eyetrax import run_9_point_calibration
    from eyetrax.utils.video import camera

    model = estimator()
    if saved:
        model.load_model(ROOT / "models/gaze.pkl")
    else:
        run_9_point_calibration(model, camera_index=device)
        model.save_model(ROOT / "models/gaze.pkl")
    with camera(device) as cap:
        while True:
            ok, frame = cap.read()
            now = clock()
            if not ok:
                return
            ft, blink = model.extract_features(frame)
            pt = model.predict(np.array([ft]))[0] if ft is not None and not blink else None
            yield Frame(now, pt)
