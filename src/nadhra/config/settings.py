import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    device: int | None = None
    sensitivity: float = 1.0
    mouth: bool = False
    preview: bool = False
    saved: bool = False


def read_key(wanted, root=ROOT):
    key = os.getenv(wanted, "").strip()
    if not key and (root / ".env").is_file():
        for line in (root / ".env").read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == wanted:
                key = value.strip().strip("'\"")
                break
    return key


def tapra_key(root=ROOT):
    return read_key("TAPRA_API_KEY", root)
