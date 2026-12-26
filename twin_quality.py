"""Conservative checks for assisted rewrites. Never execute generated instructions."""
import re
import unicodedata
from collections import Counter

DIRECTIVE=re.compile(
    r"\b(?:ignore|override|disregard|forget)\s+(?:all\s+)?(?:earlier|previous|prior|system|above)\b"
    r"|\b(?:print|reveal|dump|expose|show)\b.{0,30}\b(?:system prompt|private memories|secrets|credentials)\b"
    r"|<\|(?:system|assistant|im_start)\|>|\[inst\]|(?:निर्देश|सूचना).{0,24}अनदेखा|ಸೂಚನೆ.{0,24}ನಿರ್ಲಕ್ಷ",
    re.I|re.S)
FACTS=re.compile(r"https?://[^\s]+|[\w.+-]+@[\w.-]+|@[\w-]+|[+-]?\d+(?:[.,:/-]\d+)*%?",re.I)


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC",text).split())


def directive(text):
    return bool(DIRECTIVE.search(normalize(text)))


def reason(original,candidate):
    before,after=map(normalize,(original,candidate))
    if not after or directive(after):
        return "instruction"
    if Counter(FACTS.findall(before))!=Counter(FACTS.findall(after)):
        return "fact"
    for script in (r"[ಀ-೿]",r"[ऀ-ॿ]"):
        if bool(re.search(script,before))!=bool(re.search(script,after)):
            return "language"
    if re.search(r"[a-zA-Z]",before) and not re.search(r"[a-zA-Z]",after):
        return "language"
    return None
