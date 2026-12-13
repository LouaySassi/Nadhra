"""Live control channel for the WPF bar. Only the router thread changes state."""

import json
import queue
import subprocess
import sys
import threading
from pathlib import Path

from inputs import ms

SCRIPT = Path(__file__).with_name("inputs.py")


def supervise(router, events, commands, emit):
    workers = {}
    camera = "off"
    voice = "off"
    source = "head"
    speed = 1.0
    tier = "scribe"
    router.interactive = True
    router.feedback = emit
    holding = False
    router.mouth = False
    last_frame = 0
    previous = None

    def controls():
        for line in sys.stdin:
            events.put({"control": line.strip()})
        events.put({"control": "quit"})

    def stream(name, process):
        try:
            for line in process.stdout:
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                events.put({"worker": name, "process": process, "data": data})
        finally:
            events.put({"worker": name, "process": process, "data": None})

    def stop(name):
        nonlocal camera, voice
        old = workers.pop(name, None)
        if old is not None:
            if old.poll() is None:
                old.terminate()
            old.wait()
        if name == "camera":
            camera = "off"
        else:
            voice = "off"
        router.on_reset({"source": "gaze" if name == "camera" else "voice"})

    def start(name, args):
        nonlocal camera, voice, last_frame
        stop(name)
        controlled = args[0] == "head"
        if controlled:
            args = [*args, "--controlled"]
        child = subprocess.Popen(
            [sys.executable, "-X", "utf8", "-u", str(SCRIPT), *args],
            stdout=subprocess.PIPE,
            stdin=subprocess.PIPE if controlled else subprocess.DEVNULL,
            encoding="utf8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        workers[name] = child
        if name == "camera":
            camera = "starting"
            last_frame = 0
        else:
            voice = "starting"
        threading.Thread(target=stream, args=(name, child), daemon=True).start()

    def update_camera():
        child = workers.get("camera")
        if child and child.stdin:
            try:
                child.stdin.write(json.dumps({"speed": speed, "mouth": router.mouth}) + "\n")
                child.stdin.flush()
            except OSError:
                stop("camera")
                router.enter("paused", "Camera stopped", "trouble")

    def camera_args():
        if source == "gaze":
            return ["gaze", "--saved"]
        return ["head", "--sensitivity", str(speed)] + (["--mouth"] if router.mouth else [])

    def status():
        nonlocal previous
        state = (router.mode, camera, voice, router.mouth, speed, tier, source, router.asking)
        if state != previous:
            emit(
                "controls",
                mode=router.mode,
                asking=router.asking,
                camera=camera,
                voice=voice,
                mouth=router.mouth,
                speed=speed,
                tier=tier,
                source=source,
            )
            previous = state

    try:
        threading.Thread(target=controls, daemon=True).start()
        for args in commands:
            if not args:
                continue
            if args[0] in ("head", "gaze"):
                source = args[0]
                router.mouth = "--mouth" in args
                if "--sensitivity" in args:
                    speed = float(args[args.index("--sensitivity") + 1])
                start("camera", args)
            elif args[0] == "voice":
                # Preserve explicit local workers and previously saved offline profiles.
                tier = "local"
                if "--tapra" in args:
                    tier = "scribe" if "scribe" in args else "flash"
                start("voice", args)
        if "camera" in workers:
            router.enter("manual")
        status()
        while True:
            try:
                event = events.get(timeout=0.15)
            except queue.Empty:
                event = {}
            router.tick()
            if camera == "live" and ms() - last_frame > 600:
                camera = "lost"
                router.on_reset({"source": "gaze"})
            if "control" in event:
                cmd = event["control"]
                if cmd == "quit":
                    break
                if cmd == "pause":
                    if router.mode != "paused":
                        router.enter("paused")
                elif cmd == "resume":
                    if router.mode == "paused":
                        router.enter("manual", "Ready")
                elif cmd == "recenter" and source == "head" and "camera" in workers:
                    start("camera", camera_args())
                elif cmd == "camera":
                    if "camera" in workers:
                        stop("camera")
                    else:
                        start("camera", camera_args())
                elif cmd == "mouth" and source == "head":
                    router.mouth = not router.mouth
                    update_camera()
                elif cmd in ("faster", "slower") and source == "head":
                    speed = max(0.5, min(3.0, round(speed + (0.1 if cmd == "faster" else -0.1), 2)))
                    update_camera()
                elif cmd == "voice":
                    if "voice" in workers:
                        stop("voice")
                    else:
                        start("voice", ["voice"] + ([] if tier == "local" else ["--tapra", tier]))
                elif cmd in ("local", "flash", "scribe"):
                    if "voice" in workers:
                        stop("voice")
                    tier = cmd
            else:
                if "worker" in event:
                    name = event["worker"]
                    if workers.get(name) is not event["process"]:
                        continue
                    event = event["data"]
                    if event is None:
                        stop(name)
                        event = {"type": "exit", "source": name}
                    elif name == "camera" and event["type"] == "centering":
                        camera = "centering" if event["active"] else "lost"
                    elif name == "camera" and event["type"] == "gaze":
                        last_frame = event["capture_ms"]
                        camera = (
                            "live"
                            if event["x"] is not None and ms() - last_frame <= 500
                            else "centering" if camera == "centering" else "lost"
                        )
                        progress = (
                            event.get("hold", 0)
                            if camera == "live"
                            and not router.speech
                            and router.mode == "manual"
                            and router.mouth
                            else 0
                        )
                        if progress or holding:
                            emit("hold", progress=progress)
                        holding = bool(progress)
                    elif name == "voice" and event["type"] == "ready":
                        voice = "live"
                    elif name == "voice":
                        kind = event["type"]
                        if kind == "mic_signal":
                            voice = "live" if event["available"] else "silent"
                            status()
                            continue
                        if kind == "audio_level":
                            emit("audio_level", level=event["level"])
                            continue
                        if kind == "processing":
                            emit("processing")
                            continue
                        if kind in ("intent", "reject") or (kind == "reset" and "text" in event):
                            emit("heard", text=event.get("text", ""))
                if event:
                    try:
                        router.handle(event)
                        if event.get("reason"):
                            router.show(event["reason"] + " · Try again", "trouble")
                    except OSError:
                        router.enter("paused", "Windows action failed", "trouble")
            status()
    finally:
        if router.run:
            router.run.set()
        for name in list(workers):
            stop(name)
