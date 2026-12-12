"""Alternative pointer from mirrored nose position. No OS actions."""
import math

class Hold:
    def __init__(self):
        self.armed = False
        self.start = None

    def update(self, now, jaw, stable, point):
        if jaw < .18:
            self.armed = True
        if not stable or jaw < .42 or not self.armed:
            self.start = None
            return False
        if self.start is None:
            self.start = now
            self.anchor = point
        if math.dist(self.anchor,point) > 45:
            self.armed = False
            self.start = None
            return False
        if now-self.start >= 550:
            self.armed = False
            self.start = None
            return True
        return False

def detector():
    from mediapipe.tasks.python import vision, BaseOptions
    from pathlib import Path
    return vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(Path(__file__).parent/'models/face.task')),
        running_mode=vision.RunningMode.VIDEO, output_face_blendshapes=True))

def track(device, clock, gesture):
    import mediapipe as mp
    import cv2
    from eyetrax.utils.video import camera
    from statistics import median
    origin = pos = None
    samples = []
    prev = -1
    with detector() as model, camera(device) as cap:
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            now = max(prev+1, clock())
            image = mp.Image(image_format=mp.ImageFormat.SRGB,
                             data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            result = model.detect_for_video(image,now)
            if now-prev > 200 or not result.face_landmarks:
                pos = None
                samples.clear()
                gesture.__init__()
            prev = now
            if not result.face_landmarks:
                yield now, None, 0
                continue
            nose = result.face_landmarks[0][1]
            if origin is None:
                samples.append((nose.x,nose.y))
                if len(samples) >= 20:
                    origin = tuple(map(median,zip(*samples)))
                yield now, None, 0
                continue
            target = (.5+(origin[0]-nose.x)*5, .5+(nose.y-origin[1])*6)
            target = tuple(min(1,max(0,t)) for t in target)
            if pos is None:
                pos = target
            elif math.dist(pos,target) > .012:
                pos = tuple(a+.38*(b-a) for a,b in zip(pos,target))
            jaw = next((c.score for c in result.face_blendshapes[0]
                        if c.category_name=='jawOpen'),0)
            yield now, pos, jaw
