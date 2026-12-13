import sys
from collections.abc import Callable

from nadhra.config.defaults import MAX_DELAY_MS, SILENCE_MS
from nadhra.domain.ports import Decoder, Publish
from nadhra.voice.intent_matcher import match
from nadhra.voice.segmentation import Segment


def listen(mic, calibrate, drain, factory: Callable[[], Decoder], online, ms, emit: Publish):
    print("Stay quiet for one second", file=sys.stderr)
    floor, detect = calibrate(mic)
    emit("ready", source="voice", noise_rms=floor)
    rec = None
    segment = Segment()
    meter_at = idle_meter_at = 0
    discard_until = 0
    zero_blocks = 0
    silent = False
    while True:
        data, lost = mic.read(480)
        now = ms()
        if lost or mic.read_available > 4800:
            rec = None
            segment = Segment()
            drain(mic)
            emit("reset", source="voice", reason="Audio interrupted")
            continue
        # Muted Windows devices sometimes dither around zero by one PCM step.
        # Check the raw peak before filtering so ordinary quiet speech still counts.
        raw = bytes(data)
        samples = memoryview(raw).cast("h") if len(raw) == 960 else None
        flat = samples is not None and max(samples) <= 2 and min(samples) >= -2
        zero_blocks = zero_blocks + 1 if flat else 0
        if not silent and zero_blocks >= 50:  # 50 × 30 ms
            silent = True
            emit("mic_signal", available=False)
        elif silent and not zero_blocks:
            silent = False
            emit("mic_signal", available=True)
        block, active, level = detect(raw)
        if discard_until:
            if active:
                discard_until = now + SILENCE_MS
            if now < discard_until:
                continue
            discard_until = 0
        if rec is None:
            block = segment.begin(block, active, now)
            if block is None:
                # The bar can show input even when VAD hasn't opened a command.
                if now >= idle_meter_at:
                    emit("audio_level", level=level)
                    idle_meter_at = now + 120
                continue
            start = segment.start
            emit("speech_start", start_ms=start)
            rec = factory()
        if now >= meter_at:
            emit("audio_level", level=level)
            meter_at = now + 90
        rec.feed(block)
        state = segment.state(now, active)
        if state == "listening":
            continue
        last = segment.last
        segment = Segment()
        if state == "reset":
            rec = None
            # Never interpret the last few words of an overlong request as a new command.
            discard_until = now + SILENCE_MS
            emit("reset", source="voice", reason="Speech too long")
            continue
        emit("processing")
        text = rec.finish()
        rec = None
        if online:
            drain(mic)
        delay = ms() - last
        if delay > MAX_DELAY_MS:
            print("Late transcript discarded", file=sys.stderr)
            emit("reset", source="voice", reason="Recognition too slow", text=text)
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
