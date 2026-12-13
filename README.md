# Nadhra | نظرة

**Hands-free input for Windows using an ordinary webcam and, optionally, a microphone.** Nadhra is a two-person AI for Inclusion hackathon project focused on people who find a mouse or keyboard difficult to use.

The project started with a university professor who operates his computer with his feet. We want him to be able to navigate teaching materials, select controls and switch between his usual applications without having to speak over a lecture. A quiet interaction must work on its own. Short voice commands in Tunisian Arabic (Derja) and French can offer shortcuts when speaking is convenient.

**Repository status — prototype.** Two parts share this repository. The **input** part (`run.cmd`) tracks a pointer, recognizes candidate selections and emits events. It never clicks, types or moves the Windows cursor. **Nadhra Core** (`dock.cmd`) acts on those events: it owns desktop actions, pause, recovery, the top dock and the setup that tests pointer and voice.

[Run the demo](#run-the-demo) · [Nadhra Core](#nadhra-core) · [Architecture](#architecture) · [Event contract](#core-integration) · [Status and handoff](docs/integration/) · [French jury notes](SOUTENANCE.md)

## Desktop app

For the demo, close any running instance and run `.\demo.cmd` from the project folder. It rebuilds the release app, skips setup and starts head tracking, mouth clicks and Tapra Scribe. Run `.\demo.cmd --no-build` to launch the same demo again. `.\demo.cmd --check` rebuilds and checks the app without starting sensors. Tapra needs internet access and a configured key and uses credits for detected speech.

Double-click **Nadhra** in the project folder or run `.\dock.cmd`. On a new PC, setup runs first: it tests your pointer and your voice, then opens the bar with what passed turned on. After that the top bar opens over the desktop with live head tracking and mouth clicks enabled. Hold still facing the camera for the first 20 tracked frames. Use one display. The camera controls the real Windows cursor.

- **F8** or **Pause** stops desktop actions while sensors remain active. Pause before using a physical mouse. Resume with F8, the Resume button, a voice resume command or two mouth holds at the top center within three seconds. Close your mouth between holds.
- **Centering** waits for a steady head position. Face the screen center and hold still. Settings → Recenter restarts the head camera to learn a new center.
- **No mic input** means Windows sent a nearly flat signal for 1.5 seconds. Check the laptop microphone mute key and Windows Settings → System → Sound → Input. The warning clears when audio returns.
- **Voice ready** means the microphone is armed. The line under Voice shows the local sound level even before speech starts. **Listening** means speech was detected. **Processing** means recognition is running. The result card shows the returned transcript when available, including rejected or late speech.
- **Head** releases or reopens the camera. **Click** enables or disables mouth selection. Keep a way to resume control if you disable your only input.
- **Voice** starts or stops the microphone. Settings offers local Vosk or metered Tapra. Selecting a provider stops voice until you explicitly enable it. Tapra requires TAPRA_API_KEY in .env or the environment.
- **Settings** changes reach live. **×** closes the bar and its worker processes. Every launch turns on what passed in setup, the microphone included, with the pointer speed setup chose. The **Voice** button turns the microphone off until the next launch.
- The round buttons are, from left to right: head, mouth click, voice, pause, settings and quit. Mint means on. Rest the pointer on one to read what it does.
- After setup, run `.\build-app.ps1` to build the windowed app and create the shortcut on this PC. The shortcut depends on the project folder, Python environment, models and .NET 8 Desktop Runtime. Rebuild after moving the folder or changing WPF code.

### Reading the bar

The bar shows the live microphone level during speech, then processing status, the transcript and the outcome. A green result stays for five seconds. A red error stays for seven seconds with a brief shake when Windows motion is enabled. A new command replaces the previous message. The card and pointer ring pass clicks through to Windows. The ring fills during the mouth hold. A green ripple means Core issued the click.

Try **please scroll down**, **اهبط شوية** or **ouvre Gmail**. Commands must match a whole supported phrase. Saying “don't click” or mentioning “close” in a conversation has no direct action.

**Close the tab**, **سكر الصفحة** or **ferme l'onglet** closes a tab. In Chrome, Edge and Firefox it closes the tab you point at, cross included. Anywhere else it presses Ctrl+W, which closes the open tab or document. The local Arabic model does not understand English or French, so use **سكر الصفحة** offline, or Tapra for the other two.

For an agent task, say **نظرة، حل اليوتيوب و لوّج على تونس** in one utterance. The app accepts transcriptions such as **نظرا**, **نظره**, **نضرا**, **Nadhra** and **Nadhraa** at the start, optionally preceded by **يا**. Hold your mouth open or say **اختار** to authorize, or say **ارجع** to cancel. The prefix is checked after transcription, so it does not prevent Tapra audio uploads.

The microphone pipeline applies an 80 Hz high-pass filter and mild attenuation near the calibrated noise floor. For comparison, set `$env:NADHRA_AUDIO_FILTER='0'` in PowerShell before starting the dock. Set it back to `'1'` to restore filtering. Nearby voices can still trigger recognition.

## Run the demo

Already installed? Run **`.\run.cmd`** in PowerShell from the repository root. This starts head pointing, mouth confirmation and local Vosk in one preview. Stay quiet until voice is ready, then try a command. Esc closes both workers. The status bar shows recognized candidates. No Windows actions are executed.

For metered Tapra Flash, configure TAPRA_API_KEY in the environment or local .env first, then run `.\run.cmd --tapra`. The combined launcher never prompts for keys. Missing credentials or speech failure leave head control available. Use `.\run.cmd head --preview --mouth` to leave the microphone off.

### First installation

On Windows, install [Git](https://git-scm.com/downloads/win) and [uv](https://docs.astral.sh/uv/). Use one display, a front-facing camera and even lighting. In PowerShell run

```powershell
git clone https://github.com/LouaySassi/Nadhra.git
cd Nadhra
.\setup.cmd
.\run.cmd head --preview --mouth
```

Setup needs internet. It creates a Python 3.12 environment, installs pinned dependencies, clones upstream sources and downloads the MediaPipe face model, Tunisian Vosk archive (about 542 MB) and sample recording. It checks the archive's SHA-256 before extraction. Model files and the environment stay outside Git. Once installed, the camera and local speech modes work offline on CPU.

1. Face the screen comfortably. The first 20 tracked frames establish the neutral position.
2. Move your head toward a circle. Green indicates stability, not proof that you reached the intended target.
3. With the pointer steady, open your mouth. The target locks before the jaw movement can shift it. Hold for 350 ms until the ring completes and SELECT appears.
4. Close your mouth to rearm. Press Esc to exit. Restart to recenter.

If corners feel too far away, run `.\run.cmd head --preview --mouth --sensitivity 1.3`. The default is 1.0 and the range is 0.5–3.0. Use `--device 1` for another camera. For noisy rooms or a lecture, leave voice off. The combined demo suspends mouth selection during detected speech. Detection can lag or miss speech. When running independent workers, omit `--mouth` during speech tests.

| Command | Purpose |
|---|---|
| `.\run.cmd check` | Load both local pipelines and check a blank frame, silence and command matching |
| `.\run.cmd mock` | Simulate a selection and reset without opening sensors |
| `.\run.cmd head --mouth` | Stream pointer and selection events to the core without a preview |
| `.\run.cmd gaze --preview` | Experimental nine-point EyeTrax calibration and gaze preview |
| `.\run.cmd devices` | List audio devices |
| `.\run.cmd voice` | Local LinTO Vosk microphone recognition, optionally add `--device 1` |
| `.\dock.cmd` | Interactive top bar with live head control |
| `.\dock.cmd onboarding` | Set up and test again, with the head. Add `gaze` to calibrate and test the eyes instead |
| `.\dock.cmd voice + head --mouth` | Nadhra Core with chosen `run.cmd` modes, joined by `+` |
| `.\dock.cmd mock` | Show a simulated click on the dock. Nothing reaches the desktop |
| `.\.venv\Scripts\python.exe -X utf8 sample.py` | Time offline decoding of the supplied file |

## Nadhra Core

Needs the [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) and a finished `setup.cmd`. Run `.\dock.cmd`.

**Onboarding** runs by itself until it has succeeded once on this PC, and again with `.\dock.cmd onboarding`. Esc skips to the bar. It takes about three minutes, moves on by itself and starts the real sensors.

1. **Check** loads face tracking and speech recognition.
2. **Pointer** scores nine rings on the first attempt. With the head, rings out of reach raise the sensitivity and overshooting lowers it, for up to three rounds. With `gaze`, the nine-point EyeTrax calibration runs first, then the saved model is tested on rings that, except the center, lie between its calibration points.
3. **Voice** asks for all six commands, up to three times each, then one longer request that is only transcribed. Twelve silent seconds skip a phrase and two in a row skip voice.
4. **Result** turns on what passed and saves it in `profile.json`: 7 of 9 rings for the pointer. For voice, 5 of 6 commands including pause, with at most one mistaken for another.

New desktop setups default to Tapra Scribe. Set `TAPRA_API_KEY` in `.env` first. Earlier saved voice profiles keep their provider. Run `.\dock.cmd onboarding --local` for offline setup or `.\dock.cmd onboarding --tapra flash` for Flash.

**Routing.** [core.py](core.py) picks the mode for each event.

| You do | Mode | What happens |
|---|---|---|
| Hold your mouth open, or say a command | Manual | One immediate action: click, Page Down, Page Up, back (Alt+Left) or close tab |
| Say "open", افتح, حل or "ouvre" and a name from [shortcuts.py](shortcuts.py) | Manual | That app or site opens at once, without AI |
| Say **Nadhra** or **نظرة** followed by a request | Autonomous | The dock reads the request back. Confirm with select or resume and Gemini carries it out. Back, other speech or 15 seconds cancels |

Explicit legacy worker commands start paused. The desktop bar starts active. **F8** toggles pause. The desktop bar requires two top-center mouth holds to resume. The legacy dock uses one hold. So do the resume and pause commands. Pausing stops a running task before its next action. A lost sensor or a failed task also pauses. A mouth hold during speech is ignored, because speaking opens the mouth.

**Autonomous mode** tries the quick way first. One Gemini call gets only the words of the request and names what to open: an app from the table, or an address on one of its sites, such as a Gmail search. If that completes the request, the task ends there without a screenshot. Otherwise computer use continues from what was opened, so those tasks take one extra call. To add an app or site, add a line to `PLACES`. That also lets Gemini open any page on that site.

It needs a free Gemini key. Create one in [Google AI Studio](https://aistudio.google.com/apikey), copy `.env.example` to `.env` and fill in `GEMINI_API_KEY`. Never commit it. [agent.py](agent.py) uses Gemini 4 Hydrogen and stops after 40 steps. The free tier limits requests per minute and per day, and AI Studio shows your limits. When Gemini is busy, the dock shows "Waiting for Gemini" and the step is tried up to three more times.

- **Privacy.** A confirmed request goes to Google as text. If it needs the screen, screenshots of the main screen follow. On the free tier Google [uses this content to improve its products](https://ai.google.dev/gemini-api/docs/pricing) and keeps the screenshot conversation for a day. Use a demo account and close anything private first. Manual control and shortcuts send nothing to Google.
- **Approvals.** Core asks before Enter or Delete and blocks typing into a terminal. Gemini can also flag an action as needing a yes, and answering no to that ends the task. For other clicks that send, buy or delete, it is only *instructed* to ask. Google recommends an isolated machine for computer use, and this one acts on yours, so watch it and keep F8 in reach.

## Optional speech

For isolated tests only, use the individual commands below in separate terminals. Close the combined demo first. Wait quietly for the first second while the microphone measures room noise. After `ready`, say one phrase, then wait for the result. Ctrl+C stops listening. The voice detector cannot distinguish the user from other speakers.

| Intent | Derja examples | French example |
|---|---|---|
| Select | اختار · كليك | clique |
| Down | اهبط · انزل | descends |
| Up | اطلع · اصعد | monte |
| Back | ارجع | retour |
| Close tab | سكر الصفحة · سكر التاب | ferme l'onglet |
| Pause | وقف · توقف | pause |
| Resume | كمل · واصل | continue |

The matcher accepts a complete normalized phrase from [WORDS](src/nadhra/voice/vocabulary.py). A valid transcript outside the vocabulary produces `reject` with its text. There is no general dictation or automatic language switching in the command layer.

### Tapra test

We replaced Punica after its endpoint returned HTTP 502 during a sample test. [Tapra Scribe](https://www.tapra.tn/docs/models) supports mixed Derja, French and English. Start with Flash for speed. Compare the standard model on the same commands if accuracy is poor.

1. Create a key in the [Tapra platform](https://platform.tapra.tn/) and check [metered pricing](https://www.tapra.tn/pricing).
2. Run one command below. Enter the key at the hidden prompt or provide `TAPRA_API_KEY` through the process environment. Alternatively copy `.env.example` to `.env` in the project root and fill in the value. The environment takes precedence. Never commit credentials.
3. Test the sample before opening the microphone. The API request format is covered by mocked tests. Live accuracy and latency still require a real account.

```powershell
.\run.cmd voice --tapra --sample          # Flash, first five seconds of sample.wav
.\run.cmd voice --tapra scribe --sample   # Standard model, same clip
.\run.cmd voice --tapra                   # Flash, live microphone
.\run.cmd voice --tapra scribe            # Standard model, live microphone
```

**Privacy and cost.** Only explicit `--tapra` mode sends audio to an external service. Live mode submits each detected clip, including a brief lead-in and potentially bystanders, as a WAV file. Obtain permission first. Frames stay local. The adapters keep no new recordings, but transcripts appear on stderr and in voice events. Closing the voice process stops future uploads. No automatic provider fallback occurs.

The sample test has a 20-second read timeout. Live requests use three seconds and discard results more than 2.2 seconds after the last detected speech. Audio arriving during a request is dropped. A failed request ends the voice worker. Keep pause accessible without speech.

## Data flow and responsibilities

```mermaid
flowchart LR
    subgraph Inputs["Nadhra input"]
        C[Webcam] --> H[Head position and jaw]
        C --> E[Alternative eye tracking]
        H --> V[Stable pointer and gesture]
        E --> V
        M[Optional microphone] --> S[Speech and intent]
        V --> J[JSON Lines v1]
        S --> J
    end
    subgraph Core["Nadhra Core"]
        J --> B[Bind target and check focus]
        B --> P{Enabled and fresh?}
        P -->|Known command| W[Manual Windows action]
        P -->|Shortcut| O[Open app or site]
        P -->|Confirmed request| L[Gemini plan from text]
        L -->|Names and addresses| O
        L -->|Needs the screen| A[Gemini computer use]
        P -->|No| X[Discard]
    end
```

## Architecture

### Code dependencies

Arrows show which parts of the code use other parts. Bootstrap chooses the implementations once per worker. The domain has no driver imports.

```mermaid
flowchart TD
    CLI[Launcher and CLI] --> B[Bootstrap]
    B --> A[Application pipelines]
    B --> I[Camera, audio and speech adapters]
    B --> O[JSON Lines and optional preview]
    A --> R[Vision and voice rules]
    A --> D[Domain protocols]
    I --> D
    R --> D
    O --> D
```

[Source map](src/nadhra/) · [Architecture decisions](docs/decisions/) · [Core handoff](docs/integration/) · [Benchmarks](benchmarks/) · [Tests](tests/)

### Vision pipeline

```mermaid
flowchart LR
    A[Camera frame] --> B[MediaPipe landmarks]
    B --> N[Nose displacement]
    N --> G[Gain and dead zone]
    G --> F[Median of five points]
    B --> J[Jaw opening score]
    F --> L[Lock last stable point]
    J --> L
    L --> P[Pointer and optional selection]
```

### Mouth selection

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Armed: Jaw below 0.14
    Armed --> Locked: Stable target and jaw reaches 0.19
    Locked --> Holding: Jaw reaches 0.30
    Holding --> Locked: Score drops below 0.23
    Holding --> Selected: Hold for 350 ms
    Selected --> Armed: Close to rearm
    Locked --> Waiting: Timeout or large movement
    Holding --> Waiting: Tracking lost or cancelled
```

### Speech pipeline

```mermaid
flowchart LR
    Mic[Microphone] --> Gate[WebRTC VAD and room threshold]
    Gate --> Seg[Short utterance]
    Seg -->|Default| Local[Incremental Vosk]
    Seg -->|Explicit opt-in| Cloud[Tapra WAV request]
    Local --> Norm[Normalize text]
    Cloud --> Norm
    Norm --> Match{Known phrase?}
    Match -->|Yes| I[Intent candidate]
    Match -->|No| R[Reject]
```

### Selection across workers

The camera and voice processes can deliver messages in different orders. Core needs a short pointer history to find the point at speech onset.

```mermaid
sequenceDiagram
    participant H as Head worker
    participant V as Voice worker
    participant C as Core
    participant W as Windows
    H->>C: Stable pointer A
    alt Silent confirmation
        H->>C: Mouth hold at locked A
    else Voice confirmation
        V->>C: speech_start with onset time
        C->>C: Remember A and foreground window
        H->>C: Pointer moves to B
        V->>C: Select with same onset time
    end
    C->>C: Check pause, age, focus and target A
    opt Still valid
        C->>W: Select A once
    end
```

### Deployment and privacy

```mermaid
flowchart TB
    subgraph Laptop["One Windows laptop"]
        Cam[Camera worker] -->|Coordinates| Core[Core process]
        Voice[Voice worker] -->|Candidate commands| Core
        Voice -->|Offline| Model[Local Vosk model]
        Model --> Voice
    end
    Voice -->|Opt-in audio over HTTPS| Tapra[Tapra API]
    Tapra -->|Transcript| Voice
    Core -->|Confirmed request, then screenshots if needed| Gemini[Gemini API]
    Gemini -->|Plan or next action| Core
```

### Failure and recovery

The left side describes worker behavior. Core carries out the cancellation and recovery steps.

```mermaid
flowchart LR
    Face[Face lost] --> Null[Invalid pointer]
    Delay[Late transcript or overflow] --> Reset[Reset event]
    Error[API failure] --> Exit[Reset and voice exit]
    Null --> Cancel[Core cancels pending action]
    Reset --> Cancel
    Exit --> Cancel
    Cancel --> Recover[Check source and require deliberate resume after failure]
```
Head and eye tracking are **alternative** camera modes. We chose head tracking for the demo because it was easier to aim in our laptop trials. Combining a noisy eye estimate with a reliable head position could worsen control.

| Stage | Implementation and reasoning |
|---|---|
| Head and face | [Head tracking](src/nadhra/vision/head_tracking.py) uses MediaPipe landmarks and the jawOpen score. Mirrored nose displacement drives the pointer. A nonlinear gain improves reach, a dead zone limits jitter and smoothing reduces sudden jumps. |
| Selection | A five-sample median stabilizes coordinates. The Hold state machine remembers the stable point at jaw onset, starts timing at 0.30, tolerates small dips and requires closure below 0.14 to rearm. Large movement or tracking loss cancels a pending hold. |
| Gaze | [EyeTrax](https://github.com/ck-zhang/EyeTrax) fits a user-specific mapping from facial features to screen coordinates. Recalibrate after changing posture. Accuracy on small controls remains a limitation. |
| Speech | [Voice pipeline](src/nadhra/application/voice_pipeline.py) reads mono 16 kHz PCM in 30 ms blocks. Three active blocks trigger onset. About 600 ms of quiet ends a phrase. Utterances over twelve seconds reset. |
| Recognition | [Vosk](https://github.com/alphacep/vosk-api) uses the [LinTO Tunisian model](https://huggingface.co/linagora/linto-asr-ar-tn-0.1) locally. [Tapra adapter](src/nadhra/adapters/speech/tapra.py) submits short clips to the [Tapra API](https://www.tapra.tn/docs). Both feed the same matcher. |

**Design choices.** The sensor adapters translate different library outputs into one event contract. Separate producer processes let camera tracking continue while speech decoding waits. A state machine prevents repeated selections during one mouth opening. The core is the single intended owner of desktop actions, so each sensor can be tested independently.

## Core integration

Core already does what this section describes. See the [status and handoff](docs/integration/) for what it reads from each event and what is still open.

Start `inputs.py head --mouth` or `inputs.py gaze` and optionally `inputs.py voice` in the same Windows session using the project interpreter. Read each stdout pipe continuously as JSON Lines. Inherit or drain stderr separately. Both camera modes use the historical event name `gaze`. All times are monotonic milliseconds on the same computer. Coordinates are pixels from the top left of one screen.

```json
{"v":1,"type":"gaze","t_ms":10002,"capture_ms":10000,"x":820,"y":450,"stable":true,"width":1920,"height":1080}
{"v":1,"type":"gesture","t_ms":10355,"source":"head","gesture":"mouth_hold","intent":"select","x":820,"y":450,"capture_ms":10350}
{"v":1,"type":"intent","t_ms":12900,"intent":"down","text":"اهبط","start_ms":11800,"end_ms":12480,"delay_ms":420}
```

- **Pointer and gesture.** Ignore missing, unstable or stale coordinates. Confirm at the locked gesture coordinates only once. Disable dwell when mouth confirmation is active.
- **Voice.** On `speech_start`, remember the foreground window and latest stable target at or before `start_ms`. Pair an `intent` by that timestamp. Check freshness and window identity before acting. A spoken select refers to the original target.
- **Recovery.** Cancel pending actions on `reject`, `reset`, tracking loss, process exit or expired data. The core should start paused, provide an independent stop and require deliberate resume after failure. Never wire mock events to live desktop actions.

## Validation and next steps

Run `.\.venv\Scripts\python.exe -m unittest -v` for gesture, pointer, router and mocked API tests, and `.\dock.cmd --check` for the setup scoring. In one local CPU trial, Vosk decoded 15 seconds of published audio in 1.36 seconds excluding startup. Short commands were often misrecognized in our live tests. File throughput alone says little about interaction quality.

Before the demo, try all nine targets three times. Count first-attempt hits, misses and accidental selections. Repeat each command five times and include unrelated conversation. Compare correct intents, rejects, wrong actions and the 95th percentile of `delay_ms` while the camera runs.

The next milestone is a silent workflow in a real teaching application with selection, scrolling, pause and recovery. Then compare task completion, fatigue and assistance needed with the user's current method, with consent. The prototype has yet to establish independent usability for its intended users.
