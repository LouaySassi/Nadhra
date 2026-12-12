import time
from contextlib import contextmanager


def ms():
    return time.monotonic_ns() // 1_000_000


@contextmanager
def worker(emit, source):
    try:
        yield
    finally:
        emit("reset", source=source)
