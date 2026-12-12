import json
import queue
import threading
import unittest
from unittest.mock import patch

import anthropic
import httpx2
from PIL import Image

import agent
import desktop
from core import CONFIRM, Router

class Desktop:
    def __init__(self):
        self.did, self.window = [], 1

    def size(self):
        return 1920, 1080

    def foreground(self):
        return self.window

    def move(self, x, y):
        self.at = x, y

    def click(self):
        self.did.append(("click", *self.at))

    def press(self, keys):
        self.did.append(keys)

class RouterTests(unittest.TestCase):
    def setUp(self):
        self.now, self.desktop, self.tasks, self.shown = 10000, Desktop(), [], []
        self.router = Router(self.desktop, self.start, lambda *state: self.shown.append(state), lambda: self.now)

    def start(self, task):
        self.tasks.append(task)
        self.stop = threading.Event()
        return self.stop

    def look(self, x=960, y=540, stable=True):
        self.router.handle(dict(type="gaze", capture_ms=self.now, x=x, y=y, stable=stable, width=1920, height=1080))

    def hold(self, x=960, y=540):
        self.look(x, y)
        self.router.handle(dict(type="gesture", source="head", intent="select", x=x, y=y, capture_ms=self.now))

    def say(self, intent=None, text="", late=0, between=lambda: None):
        start = self.now
        self.router.handle(dict(type="speech_start", start_ms=start))
        between()
        self.now += 900+late
        self.router.handle(dict(type="intent" if intent else "reject", intent=intent, text=text, start_ms=start, end_ms=start+500))

    def ask(self):
        reply = queue.Queue()
        self.router.handle(dict(type="agent", run=self.stop, text="Send it?", reply=reply))
        return reply

    def begin(self):
        self.say("resume")
        self.say(text="open my biology slides")
        self.say("select")

    def test_starts_paused(self):
        self.hold()
        self.say("down")
        self.say(text="open my biology slides")
        self.assertEqual((self.desktop.did, self.tasks, self.router.mode), ([], [], "paused"))

    def test_manual(self):
        self.say("resume")
        self.say("down")
        self.say("back")
        self.hold(100, 200)
        self.assertEqual(self.desktop.did, ["Page_Down", "alt+Left", ("click", 100, 200)])
        self.say("pause", late=9000)
        self.say("down")
        self.assertEqual(len(self.desktop.did), 3)

    def test_select_uses_the_target_from_speech_start(self):
        self.say("resume")
        self.look(100, 200)
        self.say("select", between=lambda: self.look(900, 900))
        self.assertEqual(self.desktop.did, [("click", 100, 200)])
        self.now += 5000
        self.say("select")  # that target is stale by now
        self.assertEqual(len(self.desktop.did), 1)

    def test_drops_late_and_moved(self):
        self.say("resume")
        self.say("down", late=5000)
        self.say("down", between=lambda: setattr(self.desktop, "window", 2))
        self.say("resume", between=self.hold)
        self.look()
        self.look(None)
        self.router.handle(dict(type="gesture", intent="select", capture_ms=self.now))
        self.assertEqual(self.desktop.did, [])

    def test_dock_is_the_silent_pause(self):
        self.hold(960, 60)
        self.assertEqual(self.router.mode, "manual")
        self.hold(960, 60)  # below the dock this is an ordinary click
        self.hold(960, 10)
        self.assertEqual((self.desktop.did, self.router.mode), ([("click", 960, 60)], "paused"))

    def test_task_needs_a_yes(self):
        self.say("resume")
        self.say(text="two words")
        self.assertEqual(self.router.mode, "manual")
        for cancel in (lambda: self.say("back"), lambda: self.say(text="some other people talking"),
                       lambda: self.router.handle(dict(type="reset", source="voice"))):
            self.say(text="open my biology slides")
            self.assertEqual(self.router.mode, "confirm")
            cancel()
            self.assertEqual((self.router.mode, self.tasks), ("manual", []))
        self.say(text="open my biology slides")
        self.now += CONFIRM+1
        self.router.tick()
        self.assertEqual(self.router.mode, "manual")
        self.say(text="open my biology slides")
        self.hold()
        self.assertEqual((self.tasks, self.router.mode, self.desktop.did), (["open my biology slides"], "auto", []))

    def test_manual_is_off_while_the_agent_works(self):
        self.begin()
        self.hold()
        self.say("down")
        self.assertEqual((self.desktop.did, self.stop.is_set()), ([], False))
        self.router.handle(dict(type="agent", run=self.stop, text="Done", ok=True))
        self.assertEqual(self.router.mode, "manual")

    def test_every_stop_reaches_the_agent(self):
        for stop in (lambda: self.say("pause"), lambda: self.say("back"), lambda: self.hold(960, 10),
                     lambda: self.router.handle(dict(type="hotkey")), lambda: self.router.handle(dict(type="exit"))):
            self.begin()
            reply = self.ask() if stop.__code__.co_names[0] != "say" else None
            stop()
            self.assertTrue(self.stop.is_set())
            self.assertEqual(self.router.mode, "paused")
            if reply:
                self.assertFalse(reply.get_nowait())
            self.router.handle(dict(type="agent", run=self.stop, text="late", ok=True))
            self.assertFalse(self.ask().get_nowait())
            self.assertEqual(self.router.mode, "paused")

    def test_approval(self):
        self.begin()
        for answer, expected in ((self.hold, True), (lambda: self.say("resume"), True), (lambda: self.say("back"), False),
                                 (lambda: self.say(text="background talk"), False)):
            reply = self.ask()
            answer()
            self.assertEqual(reply.get_nowait(), expected)
            self.assertEqual((self.router.mode, self.desktop.did), ("auto", []))

class AgentTests(unittest.TestCase):
    """The real SDK loop against a scripted API and a recorded desktop."""

    def go(self, *turns, ask=lambda question: True, stop=None, terminal=False):
        self.requests, self.did, self.notes = [], [], []
        turns = iter(turns)
        def reply(request):
            self.requests.append(json.loads(request.content))
            turn = next(turns)
            if isinstance(turn, int):
                return httpx2.Response(turn, json={"type": "error", "error": {"type": "x", "message": "x"}})
            content, reason = turn if isinstance(turn, tuple) else (turn, "tool_use")
            return httpx2.Response(200, json=dict(id="msg_1", type="message", role="assistant", model=agent.MODEL, content=content,
                                                  stop_reason=reason, stop_sequence=None, usage=dict(input_tokens=1, output_tokens=1)))
        real = anthropic.Anthropic
        client = lambda **options: real(api_key="test", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(reply)))
        record = lambda name: lambda *args, **options: self.did.append((name, *args))
        with patch.object(anthropic, "Anthropic", client), patch.multiple(
                desktop, size=lambda: (2560, 1440), screenshot=lambda: Image.new("RGB", (2560, 1440)), move=record("move"),
                click=record("click"), press=record("press"), type_text=record("type"), scroll=record("scroll"),
                terminal_focused=lambda: terminal):
            return agent.run("open my slides", stop or threading.Event(), ask, self.notes.append)

    @staticmethod
    def call(name, **input):
        return dict(type="tool_use", id="toolu_"+name, name=name, input=input, toolset_name="computer")

    END = ([dict(type="text", text="Slides are open.")], "end_turn")

    def results(self, request):
        return self.requests[request]["messages"][-1]["content"]

    def test_run(self):
        self.assertEqual(self.go([dict(type="text", text="Looking"), self.call("screenshot")],
                                 [self.call("left_click", coordinate=[640, 360]), self.call("type", text="biology")], self.END),
                         (True, "Slides are open."))
        self.assertEqual(self.did, [("move", 1280, 720), ("click",), ("type", "biology")])
        self.assertEqual(self.notes[0], "Looking")
        tools = {tool.get("type", "custom"): tool for tool in self.requests[0]["tools"]}
        self.assertFalse(tools["computer_toolset_20260801"]["configs"]["hold_key"]["enabled"])
        image = self.results(1)[0]
        self.assertEqual((image["toolset_name"], image["content"][0]["type"]), ("computer", "image"))

    def test_enter_needs_approval(self):
        for call in (self.call("key", text="ctrl+Return"), self.call("type", text="hello\n")):
            asked = []
            self.go([call], self.END, ask=lambda question: asked.append(question))
            self.assertEqual((len(asked), self.did), (1, []))
            self.assertTrue(self.results(1)[0]["is_error"])
        self.go([self.call("key", text="Return")], self.END)
        self.assertEqual(self.did, [("press", "Return")])

    def test_refuses(self):
        self.go([self.call("type", text="dir")], self.END, terminal=True)
        self.go([self.call("left_click", coordinate=[1280, 5])], self.END)
        self.assertEqual(self.did, [])

    def test_stop_ends_the_run_before_the_next_action(self):
        stop = threading.Event()
        def ask(question):
            stop.set()
            return True
        turn = [self.call("key", text="Return"), self.call("left_click", coordinate=[1, 1])]
        self.assertEqual(self.go(turn, self.END, ask=ask, stop=stop), (False, "Stopped"))
        self.assertEqual((self.did, len(self.requests)), ([], 1))

    def test_failures(self):
        with patch("sys.stderr"):
            self.assertEqual(self.go(401), (False, "Claude sign-in needed"))
            self.assertEqual(self.go(500), (False, "Claude returned an error"))
        self.assertEqual(self.go(([], "refusal")), (False, "Claude declined this task"))

class KeyTests(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(desktop.keys("ctrl+Page_Down"), [0x11, 0x22])
        self.assertEqual(desktop.keys("alt+Left"), [0x12, 0x25])
        with self.assertRaises(ValueError):
            desktop.keys("ctrl+nonsense")
