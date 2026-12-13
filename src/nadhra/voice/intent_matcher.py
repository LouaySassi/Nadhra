"""Whole phrases only. Never promote a word found inside conversation."""

import re

from nadhra.domain.intents import Intent

from .normalization import normalize
from .vocabulary import WORDS

PHRASES = {
    "up": ("scroll up", "page up", "monte un peu", "اطلع شوية", "اطلع الفوق"),
    "down": ("scroll down", "page down", "descends un peu", "اهبط شوية", "اهبط اللوطة"),
    "select": ("click", "click here", "clique ici", "اعمل كليك"),
    "back": ("go back", "ارجع لتالي"),
    "close": (
        "close tab",
        "close this tab",
        "close the page",
        "close this page",
        "ferme onglet",
        "ferme cet onglet",
        "ferme la page",
        "سكر تاب",
        "سكر التاب هذي",
        "سكر الصفحة هذي",
        "سكرلي الصفحة",
        "اغلق الصفحة",
    ),
    "pause": ("pause tracking", "وقف التحكم"),
    "resume": ("resume", "resume tracking", "كمل التحكم"),
}
ALIASES = {
    normalize(word): intent
    for intent, words in WORDS.items()
    for word in (*words, *PHRASES[intent])
}
POLITE = r"(?:please|s['’]il (?:te|vous) pla[iî]t|بالله|يعيشك)"
# Normalize only the name so the agent receives the original task verbatim.
WAKE = re.compile(r"^(?:(?:يا|ya)[\s,،]+)?([^\s,:،.!?؟؛…—–-]+)[\s,:،.!?؟؛…—–-]+(.+)$", re.I)
WAKE_NAME = re.compile(r"ن[ظضذزد]ر(?:ة|ه|ا{1,2}|ى)|n[ae](?:dh?|th|z)a?ra{1,2}h?")
NEGATIVE = re.compile(r"\b(?:do not|don['’]?t|not|never|no|ne|pas|لا|ما|موش|مش|بلاش|مات\w+ش)\b")


def command_text(text: str) -> str:
    key = re.sub(r"[,،!?.:؟]+", " ", normalize(text)).replace("’", "'")
    key = " ".join(key.split())
    key = re.sub("^" + POLITE + r"\s+", "", key)
    return re.sub(r"\s+" + POLITE + "$", "", key)


def match(text: str) -> Intent | None:
    return ALIASES.get(command_text(text))


def request(text: str) -> str | None:
    found = WAKE.fullmatch(text.strip())
    if not found or not WAKE_NAME.fullmatch(normalize(found[1])):
        return None
    task = found[2].strip()
    if not task or NEGATIVE.search(normalize(task)) or len(task.split()) < 2:
        return None
    return task
