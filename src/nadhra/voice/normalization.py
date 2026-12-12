import re


def normalize(text):
    key = re.sub(r"[\u064b-\u065fـ]", "", text.lower()).translate(str.maketrans("أإآ", "ااا"))
    key = re.sub(r"[^\w\s]+$", "", key.strip())
    return " ".join(key.split())
