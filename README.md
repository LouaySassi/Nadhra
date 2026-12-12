# Nadhra • Windows input lab
## Demo update
Run `.\run.cmd head --preview --mouth`. Center your face for 20 frames. Move your nose to aim, wait for green, then open your mouth to 0.30 and hold for 350 ms. The ring marks progress at the locked position. Close below 0.14 to rearm. SELECT means a candidate, no Windows action. Esc exits. Head and gaze are alternative camera modes. Omit --mouth when speaking. The core receives the same gaze coordinates from either process. A new event has type gesture, source head, gesture mouth_hold, intent select, x, y and capture_ms. Validate freshness, active target and pause state. Disable dwell when using mouth confirmation.

Voice is optional. Stay quiet for the first second. Local Vosk remains the default. Use `.\run.cmd voice --fennec --sample` to send five seconds of the included recording to Punica once (metered, no microphone). The live option `.\run.cmd voice --fennec` sends detected clips including nearby voices and brief pre-roll to Punica and consumes credits. Use only with permission. Enter your key at the hidden prompt or supply PUNICA_API_KEY locally. No files saved. Pause between commands until the result appears. Audio during a request is discarded. Responses later than 2.2 seconds from last speech are dropped. Network errors stop the voice process. Keep pause independent. Never claim fully offline speech when using Fennec.
Run PowerShell in this folder. On a second laptop copy the tracked files only, install Git and uv, then run ` .\setup.cmd ` online once. The cloned Vosk source is for inspection. Runtime uses the Windows wheel. MediaPipe supplies OpenCV contrib, which already provides cv2 for EyeTrax.

## Independent tests
- `.\run.cmd mock` emits simulated selection then tracking reset. Python 3.12 alone can also run `python inputs.py mock`.
- `.\run.cmd check` tests a blank frame, silence and matching. No sensor access.
- `.\.venv\Scripts\python.exe -X utf8 sample.py` measures file decoding excluding model loading. RTF below 1 means faster than playback.
- `.\run.cmd devices` lists audio devices. Run `.\run.cmd voice` and wait for ready. Optional `--device 1`. Speak one command and pause. Read transcript on stderr and intent or reject on stdout. Ctrl+C exits. Try وقف / كمل / اهبط / اطلع / اختار / ارجع and then French. Edit WORDS only for distinctive variants. Never map arbitrary fragments. The recognizer may output Arabic script even for French.
- `.\run.cmd gaze --preview` on one display with other camera apps closed. Optional `--device 0`. Look at each calibration dot without moving your head. Then look at the nine circles. Green indicates five estimates within 80 px of the median, orange means unstable. Stable can still be wrong. Esc exits preview. Recalibrate after moving.
- Open a second terminal and repeat voice during preview. No mouse or keyboard actions are generated. No recordings stored by the adapters. Transcripts are visible in terminal. Do not retain logs without consent.

## Core contract v1
Launch two local Python subprocesses with inputs.py gaze and inputs.py voice, cwd here, UTF-8. Read stdout continuously as JSON Lines in separate readers. Inherit stderr. One PC, monotonic milliseconds, t_ms at emission. Never compare clocks across laptops.
- gaze gives capture_ms (frame read), x/y in screen pixels from top left, width/height and stable. Null or unstable means no selectable target. Keep a short history. Reject stale samples even if stable.
- speech_start gives start_ms (estimated first voiced frame). Snapshot foreground window and latest stable gaze at or just before onset. Allow for cross-stream delivery order.
- intent gives same start_ms, end_ms, delay_ms from last observed voiced block, and intent in pause/resume/up/down/select/back. This is a candidate. Only select requires gaze. Bind once to original target. Reject changed window, duplicates and expired results. Never select at current cursor by default.
- reject, reset, EOF, timeouts or invalid data cancel pending selection. Require explicit resume after failure. The core owns safety, mode, confirmation and execution. Voice pause alone is insufficient as an emergency stop.
- ready is informational. Gaze is available only after valid samples. Mock is a fixture, never connect it to live desktop actions.

## Compare laptops
Use the same mic if possible, same lighting, scale, distance and independent calibration. Plug in. Run 6 commands × 5 randomized trials per machine plus 10 unrelated phrases, then repeat under combined load. Count correct / rejected / wrong separately. Report p95 delay (29th sorted out of 30), resets and false intents. Look at each circle three times for two seconds, count hits inside the intended circle after settling. Pick fewer wrong actions first, then higher success and lower p95. Rehearse offline with models already loaded.
