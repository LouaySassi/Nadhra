"""Nadhra Core: routes input events to manual control or to the autonomous agent, and tells the dock what to show.

Known commands, gestures and shortcuts run at once as manual control. An explicit Nadhra request is a task: it is read back,
and only starts on the agent once confirmed. See "Core" in README.md for the rules.
"""
import contextlib
import json
import queue
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path

import shortcuts
from inputs import JsonLines, ms
from nadhra.voice.intent_matcher import command_text, request

emit = JsonLines(sys.stdout, ms)

ROOT = Path(__file__).resolve().parent
FRESH = 500          # oldest usable pointer position or gesture
LATE = 2500          # oldest usable end of speech
CONFIRM = 15000      # how long a task waits for a yes


class Router:
    """One thread calls it. Paused, manual, confirm (a task awaits a yes) or auto (the agent is working)."""

    def __init__(self, desktop, start_agent, show, clock=ms, mode="paused"):
        self.desktop, self.start_agent, self.show, self.clock = desktop, start_agent, show, clock
        self.targets = deque(maxlen=90)  # (capture_ms, x, y) of stable positions
        self.speech = None               # (start_ms, foreground window, target)
        self.run = None                  # the agent's stop event
        self.question = None             # (text, reply queue) the agent is waiting on
        self.task = self.step = ""
        self.deadline = 0
        self.mode = mode
        self.feedback = lambda *a, **kw: None
        self.resume_hold = None
        self.interactive = False
        self.mouth = True
        self.rest()

    # What the dock shows between events
    def rest(self):
        if self.speech is not None:
            return  # Camera and agent updates cannot interrupt an utterance.
        if self.question:
            self.show(self.question[0], "listening")
        elif self.mode == "confirm":
            self.show(f"Hold mouth open or say select to start · {self.task}", "listening")
        elif self.mode == "auto":
            self.show(self.step, "listening")
        else:
            self.show("Paused" if self.mode == "paused" else "", "idle")

    def enter(self, mode, text=None, mood="done"):
        """Change mode. Leaving auto always stops the agent."""
        if self.mode == "auto" and self.run:
            self.run.set()
            self.answer(False)
            self.run = None
        self.mode = mode
        self.resume_hold = None
        self.targets.clear()
        self.speech = None
        if text:
            self.show(text, mood)
        else:
            self.rest()

    def answer(self, yes):
        if self.question:
            self.question[1].put(yes)
            self.question = None

    def toggle(self):
        self.enter("manual", "Ready") if self.mode == "paused" else self.enter("paused")

    def yes(self):
        if self.question:
            self.answer(True)
            self.rest()
        else:
            self.step = self.task
            self.enter("auto")
            self.run = self.start_agent(self.task)

    def no(self):
        if self.question:
            self.answer(False)
            self.rest()
        else:
            self.enter("manual", "Cancelled", "trouble")

    @property
    def asking(self):
        return self.mode == "confirm" or self.question is not None

    def handle(self, event):
        getattr(self, "on_" + event["type"], lambda event: None)(event)

    def tick(self):
        if self.resume_hold is not None and self.clock() - self.resume_hold > 3000:
            self.resume_hold = None
            self.rest()
        if self.mode == "confirm" and self.clock() > self.deadline:
            self.no()

    def on_hotkey(self, event):
        self.toggle()

    def on_exit(self, event):
        # A sensor is gone, so nothing may keep acting on what it said.
        problem = {"voice":"Voice unavailable · Check microphone or provider",
                   "camera":"Camera unavailable · Check your webcam"}
        self.enter("paused", problem.get(event.get("source"),"Listening stopped"), "trouble")

    def on_ready(self, event):
        # The bar receives readiness in controls, without clearing a result card.
        if not self.interactive:
            self.rest()

    def on_gaze(self, event):
        if event["x"] is None:
            self.resume_hold = None
            self.targets.clear()
            if self.speech:
                self.speech = (*self.speech[:2], None)
            return
        if self.clock() - event["capture_ms"] > FRESH:
            return
        width, height = self.desktop.size()
        point = event["x"]*width/event["width"], event["y"]*height/event["height"]
        if event["stable"]:
            self.targets.append((event["capture_ms"], *point))
        if self.mode == "manual":
            self.desktop.move(*point)

    def on_gesture(self, event):
        # Speaking opens the mouth, so a hold during speech is not a click.
        if not self.mouth or self.speech or self.clock() - event["capture_ms"] > FRESH or not self.targets:
            return
        if self.clock() - self.targets[-1][0] > FRESH:
            return
        x, y = self.targets[-1][1:]  # the locked position, sent just before the gesture
        width, height = self.desktop.size()
        paused = self.mode == "paused"
        # With the cursor frozen, a single hidden target must never resume the bar.
        if self.interactive and paused:
            if y >= height*.1 or abs(x/width-.5) >= .17:
                self.resume_hold = None
                self.rest()
                return
            now = event["capture_ms"]
            if self.resume_hold is not None and 350 <= now - self.resume_hold <= 3000:
                self.enter("manual", "Ready")
            else:
                self.resume_hold = now
                self.show("Hold again to resume", "idle")
            return
        if (paused or not self.interactive) and y < height*(.1 if paused else .045) and abs(x/width-.5) < (.17 if paused else .06):
            self.toggle()
        elif self.asking:
            self.yes()
        elif self.mode == "manual":
            self.act("select", (x, y))

    def on_speech_start(self, event):
        self.resume_hold = None
        start = event["start_ms"]
        target = next((t for t in reversed(self.targets) if t[0] <= start), None)
        if target and start - target[0] > FRESH:
            target = None
        self.speech = start, self.desktop.foreground(), target and target[1:]
        self.show("Listening…", "listening")

    def on_reset(self, event):
        if event["source"] == "voice":
            self.speech = None
        else:
            self.resume_hold = None
            self.targets.clear()
            if self.speech:
                self.speech = (*self.speech[:2], None)
            if not self.asking:
                return
        if self.asking:
            self.no()
        elif not event.get("reason"):
            self.rest()

    def on_intent(self, event):
        intent, speech, self.speech = event["intent"], self.speech, None
        if intent == "pause":  # always obeyed, however late
            return self.enter("paused", "Control paused")
        if speech is None or speech[0] != event["start_ms"] or self.clock() - event["end_ms"] > LATE:
            return self.show("Command expired · Try again", "trouble")
        if self.mode == "paused":
            return self.enter("manual", "Ready") if intent == "resume" else self.show("Paused · Say resume", "idle")
        if self.asking:
            return self.yes() if intent in ("select", "resume") else self.no()
        if self.mode == "auto":
            return self.enter("paused") if intent == "back" else self.rest()
        if intent == "resume":
            return self.show("Already active", "idle")
        if speech[1] != self.desktop.foreground():
            return self.show("The window changed", "trouble")
        self.act(intent, speech[2])

    def on_reject(self, event):
        speech, self.speech = self.speech, None
        text = event.get("text", "").strip()
        fresh = (speech and speech[0] == event["start_ms"] and self.clock() - event["end_ms"] <= LATE
                 and speech[1] == self.desktop.foreground())
        if self.asking:
            self.no()
        elif self.mode == "paused":
            self.show("Not recognized · Still paused" if text else "No clear speech · Still paused", "trouble")
        elif self.mode != "manual":
            self.rest()
        elif not fresh:
            self.show("Context changed or command expired · Try again","trouble")
        elif place := shortcuts.find(command_text(text)):
            self.desktop.launch(place[1])
            self.show(f"Opening {place[0]}", "done")
        elif task := request(text):
            self.task, self.deadline = task, self.clock() + CONFIRM
            self.enter("confirm")
        else:
            self.show("Command not recognized · Try again" if text else "No clear speech · Try again", "trouble")

    def act(self, intent, target):
        """Manual control: one command, one action."""
        if intent == "select":
            if target is None:
                return self.show("No target", "trouble")
            self.desktop.move(*target)
            self.desktop.click()
            if self.interactive:
                self.feedback("ripple", x=target[0], y=target[1])
        elif intent == "close" and target and self.desktop.on_tab_strip(*target):
            # A middle click closes the tab under the pointer, on its cross or not, and does nothing to a plain title bar.
            self.desktop.move(*target)
            self.desktop.click("middle")
        else:
            # Page keys also turn slides.
            self.desktop.press({"down": "Page_Down", "up": "Page_Up", "back": "alt+Left", "close": "ctrl+w"}[intent])
        self.show({"up":"Page up", "down":"Page down", "select":"Clicked", "back":"Back", "close":"Close tab"}[intent], "done")

    # From the agent's thread, through the queue
    def on_agent(self, event):
        if event["run"] is not self.run:  # a run that was already stopped
            if "reply" in event:
                event["reply"].put(False)
        elif "reply" in event:
            self.question = event["text"], event["reply"]
            self.rest()
        elif "ok" in event:
            self.run = self.question = None
            # Failure needs a deliberate resume, like any other lost control.
            self.enter("manual" if event["ok"] else "paused", event["text"], "done" if event["ok"] else "trouble")
        else:
            self.step = event["text"]
            if not self.question:
                self.rest()

class Dry:
    """Stands in for the desktop in mock mode: mock events must never reach the real one."""
    size = staticmethod(lambda: (1280, 720))
    foreground = staticmethod(lambda: 0)

    def __getattr__(self, name):
        return lambda *args: None if name == "move" else print("Would", name, *args, file=sys.stderr)

def main(args):
    interactive = args[:1] == ["--bar"]
    if interactive:
        args = args[1:]
    events = queue.Queue()
    commands = [[]]
    for arg in args or ["voice"]:
        commands.append([]) if arg == "+" else commands[-1].append(arg)
    mock = ["mock"] in commands
    if mock:
        desktop = Dry()
    else:
        import desktop

    def start_agent(task):
        stop = threading.Event()
        if mock:
            print("Would start the agent:", task, file=sys.stderr)
            events.put(dict(type="agent", run=stop, text="Mock task", ok=True))
            return stop
        def work():
            try:
                from agent import run
            except ImportError:
                events.put(dict(type="agent", run=stop, text="Agent unavailable. Run setup.cmd", ok=False))
                return
            def ask(text):
                reply = queue.Queue()
                events.put(dict(type="agent", run=stop, text=text, reply=reply))
                try:
                    return reply.get(timeout=60)
                except queue.Empty:
                    events.put(dict(type="agent", run=stop, text="No answer", ok=False))
                    stop.set()
                    return False
            ok, text = run(task, stop, ask, lambda text: events.put(dict(type="agent", run=stop, text=text)))
            events.put(dict(type="agent", run=stop, text=text, ok=ok))
        threading.Thread(target=work, daemon=True).start()
        return stop

    def read(sensor):
        for line in sensor.stdout:
            with contextlib.suppress(json.JSONDecodeError):
                events.put(json.loads(line))
        events.put({"type": "exit"})

    def stop_key():
        try:
            desktop.hotkey(lambda: events.put({"type": "hotkey"}))
        except OSError as error:
            print(error, "- pause by voice or on the dock instead", file=sys.stderr)

    router = Router(desktop, start_agent, lambda text, mood: emit("dock", text=text, mood=mood),
                    mode="manual" if mock else "paused")
    if not mock:
        threading.Thread(target=stop_key, daemon=True).start()
    if interactive:
        from bar_session import supervise
        return supervise(router, events, commands, emit)
    sensors = [subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(ROOT/"inputs.py"), *command],
                                stdout=subprocess.PIPE, encoding="utf8") for command in commands]
    for sensor in sensors:
        threading.Thread(target=read, args=(sensor,), daemon=True).start()
    try:
        while any(sensor.poll() is None for sensor in sensors) or not events.empty():
            try:
                event = events.get(timeout=.2)
            except queue.Empty:
                router.tick()
                continue
            try:
                router.handle(event)
            except OSError as error:  # Windows refused an action
                print(error, file=sys.stderr)
                router.enter("paused", "Action failed", "trouble")
            router.tick()
    finally:
        if router.run:
            router.run.set()
        for sensor in sensors:
            sensor.terminate()

if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main(sys.argv[1:])
