# Nadhra | نظرة

**Hands-free input for Windows using an ordinary webcam and, optionally, a microphone.** Nadhra is a two-person AI for Inclusion hackathon project focused on people who find a mouse or keyboard difficult to use.

The project started with a university professor who operates his computer with his feet. We want him to be able to navigate teaching materials, select controls and switch between his usual applications without having to speak over a lecture. A quiet interaction must work on its own. Short voice commands in Tunisian Arabic (Derja) and French can offer shortcuts when speaking is convenient.

**Repository status — input prototype.** This code tracks a pointer, recognizes candidate selections and emits events. The preview draws a circle and displays SELECT. It never clicks, types or changes the Windows cursor. The second workstream, Nadhra Core, owns desktop actions, pause, recovery and an accessible toolbar. That work is outside this repository.

[Run the demo](#run-the-demo) · [Architecture](#architecture) · [Core integration](#core-integration) · [French jury notes](SOUTENANCE.md)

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
| `.\.venv\Scripts\python.exe -X utf8 sample.py` | Time offline decoding of the supplied file |

## Optional speech

For isolated tests only, use the individual commands below in separate terminals. Close the combined demo first. Wait quietly for the first second while the microphone measures room noise. After `ready`, say one phrase, then wait for the result. Ctrl+C stops listening. The voice detector cannot distinguish the user from other speakers.

| Intent | Derja examples | French example |
|---|---|---|
| Select | اختار · كليك | clique |
| Down | اهبط · انزل | descends |
| Up | اطلع · اصعد | monte |
| Back | ارجع | retour |
| Pause | وقف · توقف | pause |
| Resume | كمل · واصل | continue |

The matcher accepts a complete normalized phrase from [WORDS](src/nadhra/voice/vocabulary.py). A valid transcript outside the vocabulary produces `reject`. There is no general dictation or automatic language switching in the command layer.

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

**Privacy and cost.** Only explicit `--tapra` mode sends audio to an external service. Live mode submits each detected clip, including a brief lead-in and potentially bystanders, as a WAV file. Obtain permission first. Frames stay local. The adapters keep no new recordings, but transcripts appear on stderr. Closing the voice process stops future uploads. No automatic provider fallback occurs.

The sample test has a 20-second read timeout. Live requests use three seconds and discard results more than 2.2 seconds after the last detected speech. Audio arriving during a request is dropped. A failed request ends the voice worker. Keep pause accessible without speech.

## Data flow and responsibilities

```mermaid
flowchart LR
    subgraph Inputs["Nadhra interpretation ? this repository"]
        C[Webcam] --> H[Head position and jaw]
        C --> E[Alternative eye tracking]
        H --> V[Stable pointer and gesture]
        E --> V
        M[Optional microphone] --> S[Speech and intent]
        V --> J[JSON Lines v1]
        S --> J
    end
    subgraph Core["Nadhra Core ? separate workstream"]
        J --> B[Bind target and check focus]
        B --> P{Enabled and fresh?}
        P -->|Yes| W[Windows action]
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

[Source map](src/nadhra/) ? [Architecture decisions](docs/decisions/) ? [Core handoff](docs/integration/) ? [Benchmarks](benchmarks/) ? [Tests](tests/)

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
```

### Failure and recovery

The left side describes worker behavior. The final cancellation and recovery steps are requirements for Core.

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
| Speech | [Voice pipeline](src/nadhra/application/voice_pipeline.py) reads mono 16 kHz PCM in 30 ms blocks. Three active blocks trigger onset. About 390 ms of quiet ends a phrase. Utterances over four seconds reset. |
| Recognition | [Vosk](https://github.com/alphacep/vosk-api) uses the [LinTO Tunisian model](https://huggingface.co/linagora/linto-asr-ar-tn-0.1) locally. [Tapra adapter](src/nadhra/adapters/speech/tapra.py) submits short clips to the [Tapra API](https://www.tapra.tn/docs). Both feed the same matcher. |

**Design choices.** The sensor adapters translate different library outputs into one event contract. Separate producer processes let camera tracking continue while speech decoding waits. A state machine prevents repeated selections during one mouth opening. The core is the single intended owner of desktop actions, so each sensor can be tested independently.

## Core integration

Start `inputs.py head --mouth` or `inputs.py gaze` and optionally `inputs.py voice` in the same Windows session using the project interpreter. Read each stdout pipe continuously as JSON Lines. Inherit or drain stderr separately. Both camera modes use the historical event name `gaze`. All times are monotonic milliseconds on the same computer. Coordinates are pixels from the top left of one screen.

```json
{"v":1,"type":"gaze","t_ms":10002,"capture_ms":10000,"x":820,"y":450,"stable":true,"width":1920,"height":1080}
{"v":1,"type":"gesture","t_ms":10355,"source":"head","gesture":"mouth_hold","intent":"select","x":820,"y":450,"capture_ms":10350}
```

- **Pointer and gesture.** Ignore missing, unstable or stale coordinates. Confirm at the locked gesture coordinates only once. Disable dwell when mouth confirmation is active.
- **Voice.** On `speech_start`, remember the foreground window and latest stable target at or before `start_ms`. Pair an `intent` by that timestamp. Check freshness and window identity before acting. A spoken select refers to the original target.
- **Recovery.** Cancel pending actions on `reject`, `reset`, tracking loss, process exit or expired data. The core should start paused, provide an independent stop and require deliberate resume after failure. Never wire mock events to live desktop actions.

## Validation and next steps

Run `.\.venv\Scripts\python.exe -m unittest -v` for gesture, pointer and mocked API tests. In one local CPU trial, Vosk decoded 15 seconds of published audio in 1.36 seconds excluding startup. Short commands were often misrecognized in our live tests. File throughput alone says little about interaction quality.

Before the demo, try all nine targets three times. Count first-attempt hits, misses and accidental selections. Repeat each command five times and include unrelated conversation. Compare correct intents, rejects, wrong actions and the 95th percentile of `delay_ms` while the camera runs.

The next milestone is a silent workflow in a real teaching application with selection, scrolling, pause and recovery. Then compare task completion, fatigue and assistance needed with the user's current method, with consent. The prototype has yet to establish independent usability for its intended users.
