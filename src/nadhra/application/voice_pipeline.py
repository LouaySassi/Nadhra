import sys
from collections.abc import Callable

from nadhra.config.defaults import MAX_DELAY_MS
from nadhra.domain.ports import Decoder, Publish
from nadhra.voice.intent_matcher import match
from nadhra.voice.segmentation import Segment


def listen(mic, calibrate, drain, factory: Callable[[], Decoder], online, ms, emit: Publish):
    print("Stay quiet for one second", file=sys.stderr)
    floor, detect = calibrate(mic)
    emit("ready", source="voice", noise_rms=floor)
    rec = None
    segment = Segment()
    while True:
        data, lost = mic.read(480)
        now = ms()
        if lost or mic.read_available > 4800:
            rec = None
            segment = Segment()
            drain(mic)
            emit("reset", source="voice")
            continue
        block = bytes(data)
        active = detect(block)
        if rec is None:
            block = segment.begin(block, active, now)
            if block is None:
                continue
            start = segment.start
            emit("speech_start", start_ms=start)
            rec = factory()
        rec.feed(block)
        state = segment.state(now, active)
        if state == "listening":
            continue
        last = segment.last
        segment = Segment()
        if state == "reset":
            rec = None
            emit("reset", source="voice")
            continue
        text = rec.finish()
        rec = None
        if online:
            drain(mic)
        delay = ms() - last
        if delay > MAX_DELAY_MS:
            print("Late transcript discarded", file=sys.stderr)
            emit("reset", source="voice")
            continue
        intent = match(text)
        print(repr(text), file=sys.stderr)
        emit(
            "intent" if intent else "reject",
            intent=intent,
            text=text,
            start_ms=start,
            end_ms=last,
            delay_ms=delay,
        )
