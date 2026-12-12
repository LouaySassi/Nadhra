from typing import Protocol


class Publish(Protocol):
    def __call__(self, kind: str, **fields: object) -> None: ...


class Decoder(Protocol):
    def feed(self, pcm: bytes) -> None: ...
    def finish(self) -> str: ...
