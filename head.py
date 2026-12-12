"""Alternative pointer from mirrored nose position. No OS actions."""
import math

class Hold:
    duration = 350

    def __init__(self):
        self.armed = False
        self.start = None
        self.anchor = None
        self.previous = None
        self.locked_at = None

    def update(self, now, jaw, stable, point):
        if point[0] is None:
            self.__init__()
            return False
        if jaw < .14:
            self.armed = True
            self.anchor = self.start = self.locked_at = None
        if self.anchor is None and jaw < .19:
            self.previous = point if stable else None
        if not self.armed:
            if self.anchor is not None and (now-self.locked_at > 1800 or math.dist(self.anchor,point)>125):
                self.anchor = None
            return False
        if self.anchor is None:
            if jaw < .19:
                return False
            if self.previous is None:
                self.armed = False
                return False
            self.anchor = self.previous
            self.locked_at = now
        if math.dist(self.anchor,point) > 125 or now-self.locked_at > 1500:
            self.__init__()
            return False
        if jaw < .23:
            self.start = None
            return False
        if self.start is None:
            if jaw < .30:
                return False
            self.start = now
        if now-self.start >= self.duration:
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

def axis(offset, sensitivity):
    # Keep fine movements near center, accelerate toward the edges.
    d = offset * sensitivity
    return min(1., max(0., .5 + d * (1 + 1.5 * abs(d))))

def track(device, clock, gesture, sensitivity=1.0):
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
            target = (axis((origin[0]-nose.x)*4.3,sensitivity),
                      axis((nose.y-origin[1])*5.1,sensitivity))
            if pos is None:
                pos = target
            elif math.dist(pos,target) > .012:
                pos = tuple(a+.32*(b-a) for a,b in zip(pos,target))
            # The dead zone must not prevent reaching the last few pixels.
            pos = tuple(b if b in (0.,1.) and abs(a-b)<.013 else a
                        for a,b in zip(pos,target))
            jaw = next((c.score for c in result.face_blendshapes[0]
                        if c.category_name=='jawOpen'),0)
            yield now, pos, jaw
