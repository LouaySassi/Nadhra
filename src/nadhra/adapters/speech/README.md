# Decoder strategies

Local creates one recognizer per phrase from a shared model. Hosted sends buffered WAV to Tapra. Both implement feed and finish. Keep credentials private and mock requests in tests.

[tapra.py](tapra.py) [vosk.py](vosk.py)

Check from the project root with `.\.venv\Scripts\python.exe -m unittest -v`.

[Project guide](../../../../README.md)
