"""Time requests the way Core handles them. Calls the real Gemini API and counts against its free limits.

latency.py                    shortcuts and one-call plans for REQUESTS. Opens nothing and sends no screenshot.
latency.py --screen "task"    one task on the real desktop, with the screenshot loop alone and then with the plan first.
"""
import sys
import threading
import time
from pathlib import Path
from statistics import median
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import agent
import desktop
import shortcuts

# The request, and whether opening something should be enough to finish it.
REQUESTS = [
    ("open my email", True),
    ("حل اليوتيوب", True),
    ("find the message from the bank in my email", True),
    ("لوج على فيديو متاع بيولوجي في يوتيوب", True),
    ("cherche la météo à Tunis sur google", True),
    ("show me the way to Sousse on the map", True),
    ("open word and excel", True),
    ("reply to the last message from Sami", False),
    ("أكتب اسمي في الورقة هذي", False),
    ("remplis ce formulaire", False),
]

def plans(session):
    waits = []
    for request, expected in REQUESTS:
        opened, start = [], time.perf_counter()
        if place := shortcuts.find(request):
            kind, finished, opened = "shortcut", True, [place[1]]
        else:
            with patch.object(desktop, "launch", opened.append):
                kind, finished = "plan", agent.plan(session, request, threading.Event())[0]
        seconds = time.perf_counter()-start
        if kind == "plan":
            waits.append(seconds)
        print(f"{seconds:6.2f} s  {kind:8}  {'ok ' if finished == expected else 'BAD'}  {request}  ->  "
              f"{', '.join(opened) or 'nothing'}{'' if finished else ', then the screen'}", flush=True)
    print(f"One-call plans: median {median(waits):.2f} s, slowest {max(waits):.2f} s")

def screen(task):
    stop = threading.Event()
    threading.Thread(target=desktop.hotkey, args=(stop.set,), daemon=True).start()
    ask = lambda question: input(f"{question} y/n ").strip().lower() == "y"
    for name, plan in (("Screenshot loop alone", lambda *args: (False, "", [])), ("Plan first", agent.plan)):
        if input(f"{name}: close what the task opens, then press Enter. F8 stops. ") or stop.is_set():
            return
        start = time.perf_counter()
        with patch.object(agent, "plan", plan):
            result = agent.run(task, stop, ask, lambda text: print("  ", text))
        print(f"{time.perf_counter()-start:6.2f} s  {name}: {result}", flush=True)

if __name__ == "__main__":
    try:
        session = agent.connect()
        agent.call(session, threading.Event(), input="Say ok", store=False)  # also opens the connection, as in a running Core
    except agent.Failed as error:
        sys.exit(f"{error}. Put GEMINI_API_KEY in .env, from https://aistudio.google.com/apikey")
    if sys.argv[1:2] == ["--screen"] and len(sys.argv) == 3:
        screen(sys.argv[2])
    else:
        plans(session)
