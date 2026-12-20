"""Private, on-demand Twin recommendations. No model calls or side effects."""
import json
import unicodedata

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def boundary(char):
    # Combining marks are part of words in scripts such as Kannada and Hindi.
    return not (char.isalnum() or unicodedata.category(char).startswith("M")
                or char in "_+#")


def contains(text, term):
    start = text.find(term)
    while start >= 0:
        end = start + len(term)
        if (not start or boundary(text[start-1])) and (end == len(text) or boundary(text[end])):
            return True
        start = text.find(term, start+1)
    return False


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seeking: list[str] = Field(max_length=8)
    offering: list[str] = Field(max_length=8)
    scope: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("seeking", "offering")
    @classmethod
    def clean(cls, values):
        terms = {}
        for raw in values:
            value = " ".join(raw.split())
            if len(value) > 42 or not any(c.isalnum() for c in value) or "," in value:
                raise ValueError("Invalid topic")
            terms.setdefault(normalize(value), value)
        return list(terms.values())

    @model_validator(mode="after")
    def nonempty(self):
        if not self.seeking and not self.offering:
            raise ValueError("Add at least one topic")
        return self


def save(db, user, data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if data.scope and not db.execute(
            "SELECT 1 FROM members WHERE name=? AND circle=?", (user, data.scope)
        ).fetchone():
            raise HTTPException(404, "Circle unavailable")
        db.execute("""INSERT INTO twin_preferences(owner,seeking,offering,scope,expires)
            VALUES(?,?,?,?,unixepoch()+2592000)
            ON CONFLICT(owner) DO UPDATE SET seeking=excluded.seeking,
            offering=excluded.offering,scope=excluded.scope,expires=excluded.expires""",
            (user, json.dumps(data.seeking), json.dumps(data.offering), data.scope))
    return {}


def discover(db, user):
    profile = db.execute("""SELECT *, expires<=unixepoch() AS expired
        FROM twin_preferences WHERE owner=?""", (user,)).fetchone()
    result = {"profile": None, "matches": [], "hidden": 0}
    if not profile:
        return result
    prefs = dict(profile)
    del prefs["owner"]
    for field in ("seeking", "offering"):
        prefs[field] = json.loads(prefs[field])
    result["profile"] = prefs
    result["hidden"] = db.execute(
        "SELECT count(*) FROM twin_hidden WHERE owner=?", (user,)).fetchone()[0]
    if prefs["paused"] or prefs["expired"]:
        return result

    rows = db.execute("""SELECT p.id,p.author,p.kind,p.topic,p.body,p.published,c.title
        FROM members m JOIN posts p ON m.circle=p.circle JOIN circles c ON c.id=p.circle
        WHERE m.name=:user AND p.author!=:user AND p.kind IN ('Offer','Request')
        AND (:scope IS NULL OR p.circle=:scope)
        AND p.published>=unixepoch()-2592000
        AND NOT EXISTS (SELECT 1 FROM intros WHERE post=p.id AND guest=:user)
        AND NOT EXISTS (SELECT 1 FROM twin_hidden WHERE post=p.id AND owner=:user)
        ORDER BY p.published DESC,p.rowid DESC LIMIT 500""",
        {"user": user, "scope": prefs["scope"]})
    best = {}
    for row in rows:
        terms = prefs["seeking" if row["kind"] == "Offer" else "offering"]
        topic, body = normalize(row["topic"]), normalize(row["body"])
        hits = [t for t in terms if contains(topic, normalize(t)) or contains(body, normalize(t))]
        if not hits:
            continue
        rank = (any(normalize(t) == topic for t in hits), len(hits), row["published"])
        author = row["author"]
        if author not in best or rank > best[author][0]:
            best[author] = rank, dict(row, reasons=hits)
    result["matches"] = [item for _, item in sorted(best.values(), key=lambda x: x[0], reverse=True)[:5]]
    return result
