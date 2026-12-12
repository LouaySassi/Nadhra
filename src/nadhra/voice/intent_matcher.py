from nadhra.domain.intents import Intent

from .normalization import normalize
from .vocabulary import WORDS


def match(text: str) -> Intent | None:
    key = normalize(text)
    return next((k for k, words in WORDS.items() if key in words), None)
