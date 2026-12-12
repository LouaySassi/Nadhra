import argparse
import contextlib
import json
import os
import re
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = sys.stdout

def ms():
    return time.monotonic_ns() // 1_000_000

def emit(kind, **fields):
    print(json.dumps(dict(v=1, type=kind, t_ms=ms(), **fields)), file=OUT, flush=True)

WORDS = {
    "pause": ["وقف", "توقف", "pause"],
    "resume": ["كمل", "واصل", "continue"],
    "down": ["اهبط", "انزل", "descends"],
    "up": ["اطلع", "اصعد", "monte"],
    "select": ["اختار", "كليك", "clique"],
    "back": ["ارجع", "retour"],
}

def match(text):
    key = re.sub(r"[\u064b-\u065fـ]", "", text.lower()).translate(str.maketrans("أإآ", "ااا"))
    key = re.sub(r"[^\w\s]+$", "", key.strip())
    return next((k for k, words in WORDS.items() if " ".join(key.split()) in words), None)

def speech_model():
    import vosk
    vosk.SetLogLevel(-1)
    mdl = next((ROOT/"models").rglob("final.mdl"), None)
    if mdl is None:
        raise FileNotFoundError("Missing Tunisian model. Finish setup.cmd first.")
    path = mdl.parent.parent if mdl.parent.name == "am" else mdl.parent
    return vosk.Model(str(path))

def voice(device, tier=None, sample=False):
    online = tier is not None
    from cloud import tapra
    import numpy as np
    import requests
    key = os.getenv("TAPRA_API_KEY")
    if online and not key:
        if not sys.stdin.isatty():
            raise SystemExit("Set TAPRA_API_KEY or run from a terminal")
        from getpass import getpass
        key = getpass("Tapra API key (hidden): ").strip()
        if not key:
            raise SystemExit("Key required")
    if sample:
        import wave
        with wave.open(str(ROOT/"models/sample.wav")) as audio:
            pcm = audio.readframes(80000)
        print("Sending 5 seconds of sample.wav to Tapra (metered)",file=sys.stderr)
        start = ms()
        try:
            print(tapra(pcm,key,read_timeout=20,tier=tier), ms()-start, "ms", file=sys.stderr)
        except (requests.RequestException, KeyError, ValueError) as error:
            raise SystemExit(str(error))
        return
    if online:
        print("Sending detected speech to Tapra. Ctrl+C stops.", file=sys.stderr)
    import sounddevice as sd
    import webrtcvad
    from vosk import KaldiRecognizer
    model = None if online else speech_model()
    vad = webrtcvad.Vad(2)
    pre = deque(maxlen=10)
    rec = None
    with sd.RawInputStream(device=device, samplerate=16000, channels=1,
                           dtype="int16", blocksize=480) as mic:
        print("Stay quiet for one second", file=sys.stderr)
        def rms(data):
            return float(np.sqrt(np.mean(np.frombuffer(data,dtype=np.int16).astype(float)**2)))
        floor = np.median([rms(mic.read(480)[0]) for _ in range(34)])
        threshold = max(25, floor*1.7)
        streak = 0
        emit("ready", source="voice", noise_rms=int(floor))
        while True:
            data, lost = mic.read(480)
            now = ms()
            if lost or mic.read_available > 4800:
                rec = None
                streak = 0
                pre.clear()
                if mic.read_available:
                    mic.read(mic.read_available)
                emit("reset", source="voice")
                continue
            block = bytes(data)
            active = vad.is_speech(block, 16000) and rms(block) >= threshold
            if rec is None:
                pre.append(block)
                streak = streak+1 if active else 0
                if streak < 3:
                    continue
                streak = 0
                start = now - 90
                emit("speech_start", start_ms=start)
                rec = bytearray() if online else KaldiRecognizer(model, 16000)
                block = b"".join(pre)
                pre.clear()
            if active:
                last = now
            if online:
                rec.extend(block)
            else:
                rec.AcceptWaveform(block)
            if now - start > 4000:
                rec = None
                emit("reset", source="voice")
            elif now - last >= 390:
                try:
                    text = tapra(bytes(rec), key, tier=tier) if online else json.loads(rec.FinalResult())["text"]
                except (requests.RequestException, KeyError, ValueError) as error:
                    print("Transcription failed:", error, file=sys.stderr)
                    emit("reset", source="voice")
                    return
                if online and mic.read_available:
                    mic.read(mic.read_available)
                if ms()-last > 2200:
                    print("Late transcript discarded", file=sys.stderr)
                    emit("reset",source="voice")
                    rec = None
                    continue
                intent = match(text)
                print(repr(text), file=sys.stderr)
                emit("intent" if intent else "reject", intent=intent, text=text, start_ms=start,
                     end_ms=last, delay_ms=ms()-last)
                rec = None

def estimator():
    os.environ["EYETRAX_FACE_LANDMARKER_MODEL"] = str(ROOT/"models/face.task")
    from eyetrax import GazeEstimator
    return GazeEstimator()

def eye_frames(device, saved=False):
    import numpy as np
    from eyetrax import run_9_point_calibration
    from eyetrax.utils.video import camera
    model = estimator()
    if saved:
        model.load_model(ROOT/"models/gaze.pkl")
    else:
        run_9_point_calibration(model, camera_index=device)
        model.save_model(ROOT/"models/gaze.pkl")
    with camera(device) as cap:
        while True:
            ok, frame = cap.read()
            now = ms()
            if not ok:
                return
            ft, blink = model.extract_features(frame)
            pt = model.predict(np.array([ft]))[0] if ft is not None and not blink else None
            yield now, pt, 0

def gaze(device, preview, head=False, mouth=False, sensitivity=1.0, saved=False):
    import cv2
    import numpy as np
    from head import Hold, track
    from eyetrax.utils.screen import get_screen_size
    gesture = Hold()
    w, h = get_screen_size()
    points = deque(maxlen=5)
    if preview:
        cv2.namedWindow("Nadhra", cv2.WINDOW_NORMAL)
        cv2.setWindowProperty("Nadhra", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    flash = 0
    frames = track(device, ms, gesture, sensitivity) if head else eye_frames(device, saved)
    try:
        for now, pt, jaw in frames:
            if pt is None:
                pt = (-1,-1)
            elif head:
                pt = (pt[0]*(w-1),pt[1]*(h-1))
            if points and now - points[-1][0] > 200:
                points.clear()
            x = y = None
            stable = False
            if 0 <= pt[0] < w and 0 <= pt[1] < h:
                points.append((now, *pt))
                xy = np.array(points)[:,1:]
                x,y = map(int, np.median(xy, axis=0))
                stable = len(points)==5 and bool(np.max(np.linalg.norm(xy-[x,y],axis=1)) <= 80)
            else:
                points.clear()
            selected = mouth and gesture.update(now,jaw,stable,(x,y))
            if mouth and gesture.anchor is not None:
                x,y = gesture.anchor
                stable = True
            emit("gaze", capture_ms=now, x=x, y=y, stable=stable, width=w, height=h)
            if selected:
                emit("gesture",source="head",gesture="mouth_hold",intent="select",x=x,y=y,capture_ms=now)
                flash = now+700
            if preview:
                img = np.full((h,w,3), 35, np.uint8)
                for i in (1,3,5):
                    for j in (1,3,5):
                        cv2.circle(img,(w*i//6,h*j//6),55,(150,150,150),2)
                if x is not None:
                    cv2.circle(img,(x,y),13,(50,220,80) if stable else (20,150,255),-1)
                if head:
                    label = "Face camera and stay centered" if x is None else "Head pointer"
                    if mouth and x is not None:
                        label = "SELECT" if now < flash else f"Jaw {jaw:.2f} | open to 0.30"
                        if gesture.start is not None:
                            angle = int(360*(now-gesture.start)/gesture.duration)
                            cv2.ellipse(img,(x,y),(24,24),0,-90,angle-90,(60,230,255),5)
                        elif not gesture.armed and now >= flash:
                            label = f"Close mouth to reset | Jaw {jaw:.2f}"
                    cv2.putText(img,label,(30,55),cv2.FONT_HERSHEY_SIMPLEX,1,(255,255,255),2)
                cv2.imshow("Nadhra",img)
                if cv2.waitKey(1) & 255 in (27,113):
                    return

    finally:
        frames.close()
        emit("reset",source="gaze")
        if preview:
            cv2.destroyAllWindows()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["voice","head","gaze","check","mock","devices"])
    parser.add_argument("--device",type=int)
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--mouth",action="store_true")
    parser.add_argument("--saved",action="store_true",help="Gaze: reuse the last calibration")
    parser.add_argument("--sensitivity",type=float,default=1.,help="Head reach multiplier (0.5 to 3, default 1)")
    parser.add_argument("--tapra",nargs="?",const="flash",choices=["flash","scribe"],help="Upload detected speech to Tapra (metered)")
    parser.add_argument("--sample",action="store_true",help="Send 5 seconds of sample.wav instead of using microphone")
    args = parser.parse_args()
    if not .5 <= args.sensitivity <= 3:
        parser.error("--sensitivity must be between 0.5 and 3")
    if args.tapra and args.mode != "voice":
        parser.error("--tapra requires voice mode")
    if args.sample and not (args.mode=="voice" and args.tapra):
        parser.error("--sample requires voice --tapra")
    if args.mode=="voice":
        voice(args.device,args.tapra,args.sample)
    elif args.mode in ("gaze","head"):
        gaze(args.device or 0,args.preview,args.mode=="head",args.mouth and args.mode=="head",args.sensitivity,args.saved)
    elif args.mode=="devices":
        import sounddevice
        print(sounddevice.query_devices())
    elif args.mode=="mock":
        start = ms()
        emit("gaze",capture_ms=start,x=400,y=300,width=1280,height=720,stable=True)
        emit("speech_start",start_ms=start)
        time.sleep(.5)
        emit("intent",intent="select",start_ms=start,end_ms=start+100,delay_ms=400)
        emit("reset",source="gaze")
    else:
        import numpy as np
        import vosk, webrtcvad, sounddevice
        assert match("وقّف")=="pause" and match("لا توقف") is None
        estimator().extract_features(np.zeros((480,640,3),np.uint8))
        emit("check",source="gaze")
        rec = vosk.KaldiRecognizer(speech_model(),16000)
        rec.AcceptWaveform(bytes(32000))
        assert not json.loads(rec.FinalResult())["text"]
        emit("check",source="voice")

if __name__=="__main__":
    with contextlib.redirect_stdout(sys.stderr):
        try:
            main()
        except KeyboardInterrupt:
            pass
