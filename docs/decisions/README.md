# Architecture decisions

These decisions reflect prototype trials. Revisit them with [benchmarks](../../benchmarks/) and keep the [Core contract](../integration/) stable.

| ID | Choice | Reason and trade-off |
|---|---|---|
| 01 | Python 3.12 on CPU | Runs existing vision and speech libraries on ordinary laptops. Benchmark concurrent load before adding heavier models. |
| 02 | Clean Architecture | Keep gestures and vocabulary testable without hardware. Bootstrap owns dependency wiring. |
| 03 | Separate workers | A slow API call cannot block camera capture. Core must supervise both and handle clock ordering. |
| 04 | JSON Lines | Debuggable local IPC without a server. Consumers must drain pipes and discard stale events. |
| 05 | Head first | Team trials found EyeTrax inaccurate on small targets. Retain gaze as an experimental alternative for limited head mobility. |
| 06 | Lock before selection | Jaw motion displaced the nose pointer. Freeze the last stable point early, cancel major motion and rearm after release. Avoid while speaking. |
| 07 | Vosk and Tapra | Whisper trials struggled with mixed speech. Vosk is fast locally but misses short commands. Punica returned an upstream 502. Tapra is optional and requires a measured latency and accuracy check. |
| 08 | Local by default | Keep frames local, require explicit uploads and ignore credentials. Protect console transcripts during demos. |

Run the [project checks](../../README.md) after changing a decision.
