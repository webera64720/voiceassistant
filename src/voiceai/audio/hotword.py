import re
from typing import Iterable


HOTWORD_PATTERN = re.compile(r"\bhey\s*computer\b", re.IGNORECASE)


def contains_hotword(text: str) -> bool:
    return bool(HOTWORD_PATTERN.search(text or ""))


def normalize(text: str) -> str:
    return (text or "").strip()
