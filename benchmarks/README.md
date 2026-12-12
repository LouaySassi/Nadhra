# Evaluation protocol

Keep distance, lighting and microphone constant. Test each modality alone and under combined load. Use anonymized sessions. Count failures alongside successes.

[latency.py](latency.py) times shortcuts and one-call plans against the real Gemini API. It needs `GEMINI_API_KEY` and makes nine requests that count against the free limits. With `--screen "task"` it compares the screenshot loop with and without the plan on the real desktop.



Check from the project root with `.\run.cmd check`.

[Project guide](../README.md)
