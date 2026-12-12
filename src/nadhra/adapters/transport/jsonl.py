import json

from nadhra.domain.events import Event


class JsonLines:
    def __init__(self, stream, clock):
        self.stream = stream
        self.clock = clock

    def __call__(self, kind, **fields):
        event = Event(kind, self.clock(), fields)
        print(
            json.dumps(dict(v=1, type=event.kind, t_ms=event.time_ms, **event.fields)),
            file=self.stream,
            flush=True,
        )
