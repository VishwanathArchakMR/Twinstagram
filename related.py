"""Opt-in similarity search over topic labels, independent of publication."""
import math
import time
import os

import httpx


# Each group represents a single concept. Avoid generic associations such as
# Java and JavaScript, or ambiguous programming-language names and their uses.
GROUPS = (
    ("machine learning", "ml", "ಯಂತ್ರ ಕಲಿಕೆ", "मशीन लर्निंग"),
    ("artificial intelligence", "ai", "ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ", "कृत्रिम बुद्धिमत्ता"),
    ("natural language processing", "nlp"),
    ("large language models", "large language model", "llms", "llm"),
    ("computer vision", "कंप्यूटर विज़न"),
    ("indian sign language", "ಭಾರತೀಯ ಸಂಕೇತ ಭಾಷೆ", "भारतीय सांकेतिक भाषा"),
    ("javascript", "js"), ("typescript", "ts"),
    ("postgresql", "postgres"), ("node.js", "nodejs"),
    ("react.js", "reactjs"), ("python", "ಪೈಥಾನ್", "पायथन"),
    ("user interface design", "ui design"),
    ("user experience design", "ux design"),
    ("video editing", "ವಿಡಿಯೋ ಎಡಿಟಿಂಗ್", "वीडियो एडिटिंग"),
    ("kannada", "ಕನ್ನಡ", "कन्नड़"),
    ("hindi", "ಹಿಂದಿ", "हिन्दी", "हिंदी"),
    ("english", "ಇಂಗ್ಲಿಷ್", "अंग्रेज़ी", "अंग्रेजी"),
)
ALIASES = {key: tuple(other for other in group if other != key)
           for group in GROUPS for key in group}


def model_name():
    return os.getenv("TWIN_EMBED_MODEL", "").strip()


def unit(vector):
    if not isinstance(vector, list) or not 2 <= len(vector) <= 8192:
        raise ValueError("Invalid dimensions")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in vector):
        raise ValueError("Invalid component")
    length = math.hypot(*vector)
    if not length or not math.isfinite(length):
        raise ValueError("Invalid length")
    return [v / length for v in vector]


def embed(labels):
    if len(labels)>80 or sum(len(x) for x in labels)>3360:
        raise ValueError("Embedding budget exceeded")
    start=time.monotonic()
    response = httpx.post(
        "http://127.0.0.1:11434/api/embed", trust_env=False, timeout=12,
        json={"model": model_name(), "input": labels, "truncate": False},
    )
    response.raise_for_status()
    vectors = response.json()["embeddings"]
    if time.monotonic()-start>12 or not isinstance(vectors, list) or len(vectors) != len(labels):
        raise ValueError("Incomplete batch")
    vectors = [unit(v) for v in vectors]
    if len({len(v) for v in vectors}) != 1:
        raise ValueError("Mismatched dimensions")
    return dict(zip(labels, vectors))


def search(candidates):
    """Return a mapping from post to its strongest related preference."""
    labels = list(dict.fromkeys(label for row, terms in candidates
                                for label in [row["topic"], *terms]))
    if not labels:
        return {}
    vectors = embed(labels)
    results = {}
    for row, terms in candidates:
        topic = vectors[row["topic"]]
        score, term = max((sum(a*b for a,b in zip(topic, vectors[t])), t)
                          for t in terms)
        if score >= 0.78:
            results[row["id"]] = (score, term)
    return results


MODEL_ERRORS = (httpx.HTTPError, ValueError, TypeError, KeyError, OverflowError)
