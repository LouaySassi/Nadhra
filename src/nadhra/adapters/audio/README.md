# Microphone

Capture mono 16 kHz PCM in 480-sample blocks. Estimate ambient power from 34 quiet blocks and combine with WebRTC VAD. Drain on overflow. Noise gating cannot isolate other speakers.

[microphone.py](microphone.py) [webrtc_vad.py](webrtc_vad.py)

Check from the project root with `.\run.cmd devices`.

[Project guide](../../../../README.md)
