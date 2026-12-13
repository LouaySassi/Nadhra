import contextlib
import io
import json
import os
import queue
import threading
import unittest
from unittest.mock import patch

import requests
from PIL import Image

import agent
import desktop
import shortcuts
from core import CONFIRM, Router
from inputs import normalize

class Desktop:
    def __init__(self):
        self.did, self.window = [], 1

    def size(self):
        return 1920, 1080

    def foreground(self):
        return self.window

    def move(self, x, y):
        self.at = x, y

    def click(self, *button):
        self.did.append(("click", *self.at, *button))

    def on_tab_strip(self, x, y):
        return y < 40

    def press(self, keys):
        self.did.append(keys)

    def launch(self, target):
        self.did.append(("launch", target))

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
        self.say(text="Nadhra, open my biology slides")
        self.say("select")

    def test_starts_paused(self):
        self.hold()
        self.say("down")
        self.say(text="Nadhra, open my biology slides")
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

    def test_close_tab(self):
        self.say("close")  # paused
        self.say("resume")
        self.say("close")  # no pointer: the active tab
        self.look(500, 300)
        self.say("close")  # pointing at the page: the active tab
        self.look(500, 20)
        self.say("close")  # pointing at a tab or its cross: that tab
        self.assertEqual(self.desktop.did, ["ctrl+w", "ctrl+w", ("click", 500, 20, "middle")])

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

    def test_conversation_never_launches(self):
        self.say("resume")
        for phrase in ("open my biology slides", "oh hey close that thing", "don't open chrome",
                       "Nadhra, don't open Chrome", "click then scroll down"):
            self.say(text=phrase)
            self.assertEqual(self.router.mode,"manual")
            self.assertEqual((self.desktop.did,self.tasks),([],[]))
        self.say(text="please open Chrome")
        self.assertEqual(self.desktop.did,[("launch","chrome")])

    def test_paused_bar_ignores_single_and_expired_holds(self):
        self.router.interactive = True
        self.hold(960, 12)
        self.now += 3500
        self.router.tick()
        self.hold(960, 12)
        self.now += 500
        self.hold(300, 400)
        self.now += 500
        self.hold(960, 12)
        self.assertEqual(self.router.mode, "paused")
        self.assertFalse(self.desktop.did)

    def test_voice_survives_camera_reset_without_reusing_old_target(self):
        self.router.interactive = True
        self.say("resume")
        def lose_camera():
            self.router.on_reset({"source": "gaze"})
            self.router.on_ready({"source": "gaze"})
            self.assertEqual(self.shown[-1], ("Listening…", "listening"))
        self.look()
        self.say("select", between=lose_camera)
        self.assertEqual(self.shown[-1], ("No target", "trouble"))
        self.say("down", between=lose_camera)
        self.assertEqual(self.desktop.did, ["Page_Down"])

    def test_hands_free_feedback(self):
        cues=[]
        self.router.interactive=True
        self.router.feedback=lambda kind,**data:cues.append((kind,data))
        self.hold(960,10)
        self.assertEqual(self.router.mode,"paused")
        self.now += 750
        self.hold(960,10)
        self.hold(200,350)
        self.say("pause")
        self.hold(220,320)
        self.assertEqual(cues,[("ripple",{"x":200,"y":350})])
        self.assertEqual(self.router.mode,"paused")

    def test_task_needs_a_yes(self):
        self.say("resume")
        self.say(text="two words")
        self.assertEqual(self.router.mode, "manual")
        for cancel in (lambda: self.say("back"), lambda: self.say(text="some other people talking"),
                       lambda: self.router.handle(dict(type="reset", source="voice"))):
            self.say(text="Nadhra, open my biology slides")
            self.assertEqual(self.router.mode, "confirm")
            cancel()
            self.assertEqual((self.router.mode, self.tasks), ("manual", []))
        self.say(text="Nadhra, open my biology slides")
        self.now += CONFIRM+1
        self.router.tick()
        self.assertEqual(self.router.mode, "manual")
        self.say(text="Nadhra, open my biology slides")
        self.hold()
        self.assertEqual((self.tasks, self.router.mode, self.desktop.did), (["open my biology slides"], "auto", []))

    def test_shortcut_opens_at_once(self):
        self.say(text="open chrome")  # paused
        self.say("resume")
        self.say(text="open chrome", late=5000)
        self.assertEqual(self.desktop.did, [])
        self.say(text="Open my email.")
        self.assertEqual((self.desktop.did, self.router.mode, self.tasks), ([("launch", "https://mail.google.com/")], "manual", []))
        self.assertEqual(self.shown[-1], ("Opening Gmail", "done"))
        self.say(text="Nadhra, open my biology slides")
        self.say(text="open chrome")  # an answer other than yes cancels, it opens nothing
        self.assertEqual((len(self.desktop.did), self.router.mode), (1, "manual"))
        self.begin()
        self.say(text="open chrome")
        self.assertEqual((len(self.desktop.did), self.router.mode), (1, "auto"))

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
    """The real agent and HTTP library against a scripted Gemini and a recorded desktop."""

    def go(self, *turns, plan=(), finished=False, ask=lambda question: True, stop=None, terminal=False, launch=None, key="secret-key"):
        """plan is what the first call, the one without the screen, opens, or an HTTP status."""
        self.plans, self.requests, self.did, self.notes, self.log = [], [], [], [], io.StringIO()
        turns = iter(turns)
        def send(adapter, request, **options):
            self.assertEqual((request.url, request.headers["x-goog-api-key"]), (agent.URL, key))
            body = json.loads(request.body)
            if "response_format" in body:
                self.plans.append(body)
                turn = plan if isinstance(plan, int) else [self.text(json.dumps(dict(open=plan, finished=finished, reply="Opened.")))]
            else:
                self.requests.append(body)
                turn = next(turns)
            if isinstance(turn, Exception):
                raise turn
            status, answer = turn if isinstance(turn, tuple) else (turn, dict(error=dict(code="x", message="x"))) if isinstance(turn, int) else (
                200, dict(id=f"turn_{len(self.requests)}", steps=turn,
                          status="requires_action" if any(step["type"] == "function_call" for step in turn) else "completed"))
            response = requests.Response()
            response.status_code, response._content = status, json.dumps(answer).encode()
            return response
        record = lambda name: lambda *args: self.did.append((name, *args))
        with patch.object(requests.adapters.HTTPAdapter, "send", send), patch.dict(os.environ, GEMINI_API_KEY=key), patch.multiple(
                agent, SETTLE=0, RETRY=(0, 0), read_key=lambda name: key), patch.multiple(
                desktop, size=lambda: (2560, 1440), screenshot=lambda: Image.new("RGB", (2560, 1440)), move=record("move"),
                click=record("click"), press=record("press"), type_text=record("type"), scroll=record("scroll"), drag=record("drag"),
                launch=launch or record("launch"), terminal_focused=lambda: terminal), contextlib.redirect_stderr(self.log):
            return agent.run("open my slides", stop or threading.Event(), ask, self.notes.append)

    @staticmethod
    def call(name, **arguments):
        return dict(type="function_call", id="call_"+name, name=name, arguments=arguments)

    @staticmethod
    def text(text):
        return dict(type="model_output", content=[dict(type="text", text=text)])

    END = [dict(type="thought", signature="x"), dict(type="model_output", content=[dict(type="text", text="Slides are open.")])]
    DONE = True, "Slides are open."

    def results(self, request=1):
        """What the agent told Gemini about each action."""
        return [json.loads(result["result"][0]["text"]) for result in self.requests[request]["input"]]

    def test_run(self):
        self.assertEqual(self.go([self.call("click", x=500, y=500, intent="Click the search box"), self.call("type", text="biology")], self.END),
                         self.DONE)
        self.assertEqual(self.did, [("move", 1280, 720), ("click",), ("type", "biology")])
        self.assertEqual(self.notes, ["Click the search box"])
        first, second = self.requests
        self.assertEqual([part["type"] for part in first["input"]], ["text", "image"])
        self.assertNotIn("previous_interaction_id", first)
        self.assertEqual(second["previous_interaction_id"], "turn_1")
        self.assertEqual([(part["type"], part["call_id"], part["result"][1]["type"]) for part in second["input"]],
                         [("function_result", "call_click", "image"), ("function_result", "call_type", "image")])
        for name in ("system_instruction", "tools", "generation_config"):  # Gemini forgets these between turns
            self.assertEqual(first[name], second[name])
        computer = first["tools"][0]
        self.assertEqual((computer["type"], computer["environment"], computer["enable_prompt_injection_detection"]),
                         ("computer_use", "desktop", True))

    def test_actions(self):
        for call, expected in (
                (self.call("right_click", x=0, y=0), [("move", 0, 0), ("click", "right")]),
                (self.call("double_click", x=0, y=0), [("move", 0, 0), ("click", "left", 2)]),
                (self.call("triple_click", x=0, y=0), [("move", 0, 0), ("click", "left", 3)]),
                (self.call("move", x=250, y=500), [("move", 640, 720)]),
                (self.call("drag_and_drop", start_x=0, start_y=0, end_x=500, end_y=500), [("drag", (0, 0), (1280, 720))]),
                (self.call("scroll", x=0, y=0, direction="down"), [("move", 0, 0), ("scroll", "down", 3)]),
                (self.call("scroll", x=0, y=0, direction="up", magnitude_in_pixels=20), [("move", 0, 0), ("scroll", "up", 1)]),
                (self.call("press_key", key="PageDown"), [("press", "PageDown")]),
                (self.call("hotkey", keys=["ctrl", "s"]), [("press", "ctrl+s")]),
                (self.call("type", text="a"*30), [("type", "a"*20), ("type", "a"*10)]),
                (self.call("type", text="hello", press_enter=True), [("type", "hello"), ("press", "enter")]),
                (self.call("wait", seconds=0), []),
                (self.call("take_screenshot"), [])):
            with self.subTest(call["name"]):
                self.assertEqual(self.go([call], self.END), self.DONE)
                self.assertEqual((self.did, self.results()), (expected, [{}]))

    def test_plan_finishes_without_the_screen(self):
        url = "https://mail.google.com/mail/u/0/#search/bank"
        self.assertEqual(self.go(plan=["Chrome", url], finished=True), (True, "Opened."))
        self.assertEqual(self.did, [("launch", "chrome"), ("launch", url)])
        self.assertEqual((len(self.plans), self.requests), (1, []))
        self.assertEqual((self.plans[0]["input"], self.plans[0]["store"]), ("open my slides", False))
        self.assertNotIn("tools", self.plans[0])

    def test_plan_hands_over_to_the_screen(self):
        task = lambda: self.requests[0]["input"][0]["text"]
        self.assertEqual(self.go(self.END, plan=["Gmail"]), self.DONE)
        self.assertIn("Already opened for this request, and maybe still loading: Gmail", task())
        for plan in ([], ["Gmail", "https://evil.example/"], [1], None, 500, 429):  # one bad item drops the whole plan
            with self.subTest(plan):
                self.assertEqual(self.go(self.END, plan=plan, finished=True), self.DONE)
                self.assertEqual((self.did, len(self.plans), task()), ([], 1, "open my slides"))
        def missing(target):
            raise FileNotFoundError(target)
        self.assertEqual(self.go(self.END, plan=["Word"], finished=True, launch=missing), self.DONE)

    def test_stop_ends_the_plan_before_the_next_item(self):
        stop, did = threading.Event(), []
        def launch(target):
            did.append(target)
            stop.set()
        self.assertEqual(self.go(plan=["Word", "Excel"], finished=True, stop=stop, launch=launch), (False, "Stopped"))
        self.assertEqual((did, self.requests), (["winword"], []))

    def test_enter_and_delete_need_approval(self):
        for call in (self.call("hotkey", keys=["ctrl", "Return"]), self.call("press_key", key="Enter"), self.call("press_key", key="Delete"),
                     self.call("type", text="hello\n"), self.call("type", text="hello\r"), self.call("type", text="hello", press_enter=True)):
            with self.subTest(call["arguments"]):
                asked = []
                self.go([call], self.END, ask=lambda question: asked.append(question))
                self.assertEqual((len(asked), self.did), (1, []))
                self.assertTrue(self.requests[1]["input"][0]["is_error"])
        self.go([self.call("press_key", key="Enter")], self.END)
        self.assertEqual(self.did, [("press", "Enter")])

    def test_a_refused_action_cancels_the_rest_of_the_turn(self):
        self.go([self.call("press_key", key="Enter"), self.call("click", x=1, y=1)], self.END, ask=lambda question: False)
        self.assertEqual((self.did, ["error" in result for result in self.results()]), ([], [True, True]))

    def test_gemini_safety_decision(self):
        def turn(decision):
            return [self.call("press_key", key="Enter", safety_decision=dict(decision=decision, explanation="Sends the email"))]
        asked = []
        self.assertEqual(self.go(turn("require_confirmation"), self.END, ask=lambda question: asked.append(question) or True), self.DONE)
        self.assertEqual((asked, self.did), (["Allow? Sends the email"], [("press", "Enter")]))  # one question, not two
        self.assertEqual(self.results(), [dict(safety_acknowledgement=True)])
        self.assertEqual(self.go(turn("require_confirmation"), ask=lambda question: False), (False, "Cancelled"))
        self.assertEqual(self.did, [])
        self.assertEqual(self.go(turn("blocked")), (False, "Gemini blocked this action"))
        self.assertEqual(self.did, [])
        self.assertEqual(self.go([self.call("click", x=1, y=1, safety_decision=dict(explanation="unreadable"))], self.END), self.DONE)
        self.assertEqual(self.did, [])

    def test_ask_user(self):
        for answer, word in ((True, "yes"), (False, "no")):
            asked = []
            self.go([self.call("ask_user", question="Send it?")], self.END, ask=lambda question: asked.append(question) or answer)
            self.assertEqual((asked, self.results()), (["Send it?"], [dict(answer=word)]))

    def test_refuses(self):
        for terminal, call in ((True, self.call("type", text="dir")), (True, self.call("press_key", key="a")), (False, self.call("click", x=1200, y=5)),
                               (False, self.call("click", x=5)), (False, self.call("key_down", key="ctrl")), (False, self.call("press_key", key="nonsense"))):
            with self.subTest(call["arguments"]):
                self.assertEqual(self.go([call], self.END, terminal=terminal), self.DONE)
                self.assertEqual(self.did, [])
                self.assertIn("error", self.results()[0])

    def test_stop_ends_the_run_before_the_next_action(self):
        stop = threading.Event()
        def ask(question):
            stop.set()
            return True
        turn = [self.call("press_key", key="Enter"), self.call("click", x=1, y=1)]
        self.assertEqual(self.go(turn, self.END, ask=ask, stop=stop), (False, "Stopped"))
        self.assertEqual((self.did, len(self.requests)), ([], 1))

    def test_waits_for_a_busy_gemini(self):
        self.assertEqual(self.go(429, 503, self.END), self.DONE)
        self.assertEqual(self.notes, ["Waiting for Gemini"]*2)
        self.assertEqual(self.go(requests.ConnectionError("dropped"), self.END), self.DONE)
        for turns, calls, line in (((429, 429, 429), 3, "Gemini limit reached"), ((requests.ConnectionError("off"),)*2, 2, "No connection to Gemini"),
                                   (((429, dict(error=dict(code="quota_exceeded", message="x"))),), 1, "Gemini limit reached")):
            self.assertEqual(self.go(*turns), (False, line))
            self.assertEqual(len(self.requests), calls)

    def test_failures(self):
        self.assertEqual(self.go(key=""), (False, "Gemini key needed"))
        self.assertEqual((self.plans, self.requests), ([], []))
        invalid = 400, [dict(error=dict(code=400, message="API key not valid. Please pass a valid API key."))]  # the real answer to a wrong key
        self.assertEqual(self.go(invalid), (False, "Check the Gemini key"))
        self.assertEqual(self.go((403, dict(error=dict(message="Consumer api_key:secret-key is suspended")))), (False, "Check the Gemini key"))
        self.assertIn("is suspended", self.log.getvalue())
        self.assertNotIn("secret-key", self.log.getvalue())
        self.assertEqual(self.go(400), (False, "Gemini returned an error"))
        self.assertEqual(self.go((400, dict(error=dict(code="content_blocked", message="x")))), (False, "Gemini declined this task"))
        unfinished = dict(id="x", status="incomplete", steps=[self.call("click", x=1, y=1)])
        self.assertEqual((self.go((200, unfinished)), self.did), ((False, "The task did not finish"), []))
        with patch.object(agent, "STEPS", 2):
            self.assertEqual(self.go(*[[self.call("take_screenshot")]]*2), (False, "Stopped after 2 steps"))

class KeyTests(unittest.TestCase):
    def test_keys(self):
        self.assertEqual(desktop.keys("ctrl+Page_Down"), [0x11, 0x22])
        self.assertEqual(desktop.keys("alt+Left"), [0x12, 0x25])
        self.assertEqual(desktop.keys("Meta+ArrowDown"), [0x5B, 0x28])
        with self.assertRaises(ValueError):
            desktop.keys("ctrl+nonsense")

class ShortcutTests(unittest.TestCase):
    def test_find(self):
        for text, name in (("افتح اليوتيوب", "YouTube"), ("حل الإيميل", "Gmail"), ("ouvre l'email", "Gmail"), ("ouvre mes fichiers", "Files"),
                           ("Open Google Chrome.", "Chrome")):
            self.assertEqual(shortcuts.find(text)[0], name, text)
        for text in ("", "open", "youtube", "open the", "open youtube and play music", "close chrome", "email open"):
            self.assertIsNone(shortcuts.find(text), text)

    def test_names_can_be_matched(self):
        names = [name for _, names in shortcuts.PLACES.values() for name in names]
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            self.assertEqual(name, normalize(name))
            self.assertFalse(name.startswith("ال"), name)

    def test_resolve(self):
        self.assertEqual(shortcuts.resolve("Word"), "winword")
        self.assertEqual(shortcuts.resolve('https://www.google.com/search?q=a "b"'), "https://www.google.com/search?q=a%20%22b%22")
        for item in ("winword", "cmd", r"C:\Windows\notepad.exe", "http://www.google.com/", "file:///C:/", "https://google.com.evil.example/",
                     "https://www.google.com@evil.example/", r"https://evil.example\@www.google.com/", "https://www.google.com:8443/", "javascript:1"):
            self.assertIsNone(shortcuts.resolve(item), item)
