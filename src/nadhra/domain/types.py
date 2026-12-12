from typing import NamedTuple


class Frame(NamedTuple):
    captured_ms: int
    position: tuple[float, float] | None
    jaw: float = 0
