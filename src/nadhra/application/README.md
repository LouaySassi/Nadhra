# Worker coordination

Publish the pointer before a gesture. Pair speech onset with its result, drain cloud backlog and drop stale results. Inject synthetic frames and audio in tests. EOF cancels pending work in Core.

[lifecycle.py](lifecycle.py) [vision_pipeline.py](vision_pipeline.py) [voice_pipeline.py](voice_pipeline.py)

Check from the project root with `.\.venv\Scripts\python.exe -m unittest -v`.

[Project guide](../../../README.md)


[Demo session](session.py) starts one voice subprocess, drains its events on a reader thread and merges them on the camera loop. The queue holds 32 messages. Events waiting over 500 ms reset voice state. Detected speech cancels mouth confirmation until the user closes their mouth again. Voice failure leaves the camera active. Core should use individual worker commands when it owns process supervision.
