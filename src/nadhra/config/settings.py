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


def tapra_key(root=ROOT):
    key = os.getenv("TAPRA_API_KEY", "").strip()
    if not key and (root / ".env").is_file():
        for line in (root / ".env").read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "TAPRA_API_KEY":
                key = value.strip().strip("'\"")
                break
    return key
