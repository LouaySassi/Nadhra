# Core handoff: where we are and how the parts link

Status on 12 December 2026, branch `nadhra-core`. Start here if you work on the microphone and camera side.

**In short.** The input side says what the person did, as JSON lines. Core decides whether to act, and acts. The two are already linked: `dock.cmd` starts your workers, reads their output and controls Windows. You do not need to call Core, and the input side should never click or type.

```mermaid
flowchart TD
    Cam[Camera worker: inputs.py head --mouth] -->|JSON lines| R
    Mic[Voice worker: inputs.py voice] -->|JSON lines| R
    R[Router: core.py] -->|Known command or mouth hold| D[Windows actions: desktop.py]
    R -->|Open plus a known name| S[Shortcuts: shortcuts.py]
    R -->|Explicit Nadhra request| Y[Hands-free approval]
    Y --> P[One Gemini call from text: agent.py]
    P -->|Allowed apps and sites| D
    P -->|Needs the screen| L[Gemini computer use loop: agent.py]
    S --> D
    L -->|Click, type, scroll| D
    D -->|Screenshot| L
    R -->|Text and mood| N[Top dock: dock/]
```

The normal WPF launch uses `core.py --bar`. The bar sends control lines over stdin and renders controls and dock events from stdout. The supervisor replaces stopped sensors, ignores old worker messages and sends speed and mouth settings to the head worker without restarting it. Explicit worker commands retain the original display-only dock.

The interactive bar also receives `heard` (transcript), `processing`, `audio_level` (0–1), `hold` (0–1 progress from the gaze event) and `ripple` (physical click coordinates). These events are visual feedback only. They never authorize a desktop action.

## Who owns what

| Part | Files | Job |
|---|---|---|
| Input | `inputs.py`, `src/nadhra/` | Camera and microphone to events. No desktop actions |
| Router | `core.py` | Modes, freshness, confirmation, pause. Fixed rules, no AI |
| Shortcuts | `shortcuts.py` | The apps and sites Core may open, and how people say them |
| Agent | `agent.py` | One text-only plan, then the screenshot loop if needed |
| Windows | `desktop.py` | The only file that moves the mouse, types, opens apps or takes screenshots |
| Dock and setup | `dock/`, `dock.cmd` | Shows what Core says, and tests pointer and voice before first use |

## Run it

| Command | Use |
|---|---|
| `.\run.cmd` | Your combined demo. Shows candidates, controls nothing |
| `.\dock.cmd` | Interactive desktop bar. Starts what passed in setup, voice included. Setup runs first until it has succeeded once |
| `.\dock.cmd voice + head --mouth` | Core with chosen workers, joined by `+` |
| `.\dock.cmd mock` | Simulated click, nothing reaches the desktop |

Close one before starting the other, because both open the camera and microphone. Do not give Core the `demo` mode: its full-screen preview covers the desktop, and Core already supervises separate workers. Core needs the .NET 8 SDK.

## What Core does with each event

All times are monotonic milliseconds (`ms()`) on the same computer. Field examples are in the [main guide](../../README.md#core-integration).

| Event | Fields Core reads | What Core does |
|---|---|---|
| `ready` | none | Refreshes the dock |
| `gaze` | `capture_ms`, `x`, `y`, `stable`, `width`, `height` | Moves the cursor in manual mode and remembers stable points. `x: null` clears them. Ignored after 500 ms |
| `gesture` | `capture_ms` | Clicks the last stable point, answers yes, or toggles pause at the top middle of the screen. Ignored after 500 ms and during speech |
| `speech_start` | `start_ms` | Remembers the target and the foreground window at that moment |
| `intent` | `intent`, `start_ms`, `end_ms` | Runs the command if it matches that `speech_start`, the window has not changed and `end_ms` is under 2.5 s old. `pause` is always obeyed |
| `reject` | `text`, `end_ms` | Opens a shortcut, or routes a request prefixed by Nadhra or نظرة to hands-free approval. Otherwise shows "Not recognized" |
| `reset` | `source` | Drops the voice or pointer state and cancels a question |
| process exit | | Pauses Core. The person must resume deliberately |

## Please keep

1. **`text` on `reject`.** Shortcuts and requests depend on it. Without it only the six commands work.
2. **A `speech_start` before every `intent` or `reject`,** with the same `start_ms`.
3. **A stable `gaze` just before each `gesture`,** at the locked position. Core clicks that point.
4. **Only JSON on stdout.** Messages for people go to stderr.
5. **The worker modes `voice`, `head --mouth` and `gaze`.** Core and the setup start them by name.

A new intent needs both sides: add it to `vocabulary.py`, then to `Router.act` in `core.py`, which fails on an intent it does not know.

## What Core changed on the input side

- `voice_pipeline.py` sends `text` with every `intent` and `reject`.
- `head` and `gaze` keep their behavior. `gaze --saved` reuses the last calibration from `models/gaze.pkl`.
- `opencv_camera.py` sets an OpenCV option that shortens a webcam start of over ten seconds to under one.
- `inputs.py` also exports `normalize`, so shortcuts and commands compare text the same way, and `read_key`.
- `settings.py` reads any key from the environment or `.env` with `read_key(name)`. `tapra_key()` works as before.
- Merging the combined demo conflicted in `bootstrap.py`. Both sides were kept: `--saved` and the demo session.

## Status

| Part | State |
|---|---|
| Router, pause, confirmation, approvals | Built, automated tests pass |
| Dock and setup | Built, scoring check passes |
| Shortcuts | Built and tested with a simulated desktop. Real app launches not tried. Windows may open an app behind the current window |
| One-call plan and screenshot loop | Built for Gemini 4 Hydrogen and tested against a simulated Gemini. **Never run with a real key: we do not have one yet** |
| Speed of requests | Not measured. `benchmarks/latency.py` is ready |
| Full session with the professor | Not done |

## What would help most from the input side

1. **Longer requests.** `MAX_SPEECH_MS` resets speech after 12 seconds, and 600 ms of quiet ends a phrase. A spoken request with a short pause is cut or lost. Commands can keep the short limit.
2. **Recognition of shortcut words.** The local Vosk vocabulary lacks جيميل, اكسل, التاب, onglet, clique and descends. It has ايميل, gmail, excel, كليك and اهبط. Please try the phrases in `shortcuts.py` with a real microphone.
3. **Transcripts of full requests.** Vosk and Tapra should be compared on whole sentences, since Gemini only gets this text.

## Left for later

- Get a free key from [Google AI Studio](https://aistudio.google.com/apikey) and put it in `.env` as `GEMINI_API_KEY`. Each of us uses our own. Never commit it.
- Run `benchmarks/latency.py`, then compare with `--screen "task"`.
- If the screenshot loop is still slow: try `thinking_level` low, then a shorter `SETTLE`, both in `agent.py`.
- If the free limits are too low: Kimi K3.1 Pro on NVIDIA's free API is the backup. It has no built-in computer use, so it needs its own actions.
- "Close" alone does nothing, because one misheard word could close unsaved work. "Close the tab" and its Derja and French forms send the `close` intent.

Check from the project root with `.\.venv\Scripts\python.exe -m unittest -v`, `.\dock.cmd --check` and `.\run.cmd mock`.

[Project guide](../../README.md)
