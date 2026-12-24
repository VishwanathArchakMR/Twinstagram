"""Circle-scoped discovery and opt-in match alerts."""
import related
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
        db.execute("DELETE FROM twin_pairing WHERE owner=?", (user,))
        db.execute("DELETE FROM alert_jobs WHERE owner=?", (user,))
        db.execute("DELETE FROM twin_alerts WHERE owner=?", (user,))
        db.execute("""INSERT INTO twin_preferences(owner,seeking,offering,scope,expires)
            VALUES(?,?,?,?,unixepoch()+2592000)
            ON CONFLICT(owner) DO UPDATE SET seeking=excluded.seeking,
            offering=excluded.offering,scope=excluded.scope,expires=excluded.expires""",
            (user, json.dumps(data.seeking), json.dumps(data.offering), data.scope))
    return {}


def discover(db, user, *, semantic=False, eligible=None):
    profile = db.execute("""SELECT *, expires<=unixepoch() AS expired
        FROM twin_preferences WHERE owner=?""", (user,)).fetchone()
    result = {"profile": None, "matches": [], "hidden": 0}
    if not profile:
        return result
    prefs = dict(profile)
    del prefs["owner"]
    for field in ("seeking", "offering"):
        prefs[field] = json.loads(prefs[field])
    prefs["watching"] = bool(db.execute(
        "SELECT 1 FROM twin_watch WHERE owner=?", (user,)).fetchone())
    result["profile"] = prefs
    result["hidden"] = db.execute(
        "SELECT count(*) FROM twin_hidden WHERE owner=?", (user,)).fetchone()[0]
    if prefs["paused"] or prefs["expired"]:
        return result

    result["model_available"] = bool(related.model_name())
    result["alerts"] = list(alerts(db, user, prefs))
    rows = db.execute("""SELECT p.id,p.author,p.kind,p.topic,p.body,p.published,c.title
        FROM members m JOIN visible_posts p ON m.circle=p.circle JOIN circles c ON c.id=p.circle
        WHERE NOT EXISTS (SELECT 1 FROM excluded e WHERE e.owner=m.name AND e.target=p.author) AND m.name=:user AND p.author!=:user AND p.kind IN ('Offer','Request')
        AND (CAST(:scope AS TEXT) IS NULL OR p.circle=:scope)
        AND p.published>=unixepoch()-2592000
        AND NOT EXISTS (SELECT 1 FROM intros WHERE post=p.id AND guest=:user)
        AND NOT EXISTS (SELECT 1 FROM twin_hidden WHERE post=p.id AND owner=:user)
        ORDER BY p.published DESC,p.rowid DESC LIMIT 500""",
        {"user": user, "scope": prefs["scope"]})
    best = {}
    candidates = []
    for row in rows:
        terms = prefs["seeking" if row["kind"] in ("Offer","Event") else "offering"]
        if not terms:
            continue
        if eligible is not None:
            eligible.add(row["id"])
        topic, body = normalize(row["topic"]), normalize(row["body"])
        hits, aliases = evidence(terms, topic, body)
        if not hits:
            if semantic and len(candidates) < 64:
                candidates.append((row, terms))
            continue
        direct = len(hits) - len(aliases)
        rank = (any(normalize(t) == topic for t in hits), direct, len(hits), row["published"])
        author = row["author"]
        if author not in best or rank > best[author][0]:
            best[author] = rank, dict(row, reasons=hits, aliases=aliases)
    result["matches"] = [item for _, item in sorted(best.values(), key=lambda x: x[0], reverse=True)[:5]]
    if semantic and result["model_available"]:
        candidates = [(row, terms) for row, terms in candidates if row["author"] not in best]
        try:
            scores = related.search(candidates)
        except related.MODEL_ERRORS:
            result["model_error"] = True
            return result
        extras = {}
        for row, _ in candidates:
            if row["id"] not in scores:
                continue
            score, term = scores[row["id"]]
            author = row["author"]
            if author not in extras or score > extras[author][0]:
                extras[author] = score, dict(row, reasons=[term], semantic=True)
        result["related"] = [item for _, item in sorted(
            extras.values(), key=lambda x: x[0], reverse=True)[:3]]
    return result


def evidence(terms, topic, body):
    hits = [term for term in terms if contains(topic, normalize(term))
            or contains(body, normalize(term))]
    covered = {normalize(term) for term in hits}
    aliases = []
    for term in terms:
        key = normalize(term)
        variants = related.ALIASES.get(key, ())
        if key in covered or covered.intersection(variants):
            continue
        for alias in variants:
            if contains(topic, alias) or contains(body, alias):
                hits.append(term)
                covered.add(key)
                aliases.append({"term": term, "found": alias})
                break
    return hits, aliases


def on_publish(db, pid, recipient=None):
    """Record references only, in the transaction publishing this post."""
    post = db.execute("SELECT * FROM visible_posts WHERE id=?", (pid,)).fetchone()
    if not post or post["kind"] not in ("Request", "Offer", "Event"):
        return
    field = "seeking" if post["kind"] in ("Offer","Event") else "offering"
    topic, body = normalize(post["topic"]), normalize(post["body"])
    subscribers = db.execute("""
        SELECT t.owner,t.seeking,t.offering FROM twin_watch w
        JOIN twin_preferences t ON t.owner=w.owner
        JOIN members m ON m.name=w.owner AND m.circle=:circle
        WHERE NOT EXISTS (SELECT 1 FROM excluded e WHERE e.owner=w.owner AND e.target=:author) AND w.owner!=:author AND (CAST(:recipient AS TEXT) IS NULL OR w.owner=:recipient) AND t.paused=0 AND t.expires>unixepoch()
          AND (t.scope IS NULL OR t.scope=:circle)
    """, dict(post,recipient=recipient))
    for row in subscribers:
        if evidence(json.loads(row[field]), topic, body)[0]:
            db.execute("INSERT OR IGNORE INTO twin_alerts VALUES(?,?)", (row["owner"], pid))


# Recheck access and suppression whenever the badge or the list is read.
VISIBLE = """
    FROM twin_alerts a JOIN visible_posts p ON p.id=a.post
    JOIN twin_preferences t ON t.owner=a.owner
    JOIN members m ON m.name=a.owner AND m.circle=p.circle
    JOIN circles c ON c.id=p.circle
    WHERE (p.kind!='Event' OR EXISTS(SELECT 1 FROM moments mo WHERE mo.post=p.id AND mo.starts>unixepoch()))
      AND NOT EXISTS (SELECT 1 FROM excluded e WHERE e.owner=a.owner AND e.target=p.author) AND a.owner=? AND t.paused=0 AND t.expires>unixepoch()
      AND (t.scope IS NULL OR t.scope=p.circle)
      AND p.published>=unixepoch()-2592000
      AND NOT EXISTS (SELECT 1 FROM intros WHERE guest=a.owner AND post=p.id)
      AND NOT EXISTS (SELECT 1 FROM twin_hidden WHERE owner=a.owner AND post=p.id)
"""


def unread(db, user):
    return db.execute("SELECT count(*) " + VISIBLE, (user,)).fetchone()[0]


def alerts(db, user, prefs):
    rows = db.execute("""SELECT p.id,p.topic,p.author,p.body,p.kind,c.title """
                      + VISIBLE + " ORDER BY p.published DESC,p.rowid DESC LIMIT 5", (user,))
    for row in rows:
        terms = prefs["seeking" if row["kind"] in ("Offer","Event") else "offering"]
        hits, aliases = evidence(terms, normalize(row["topic"]), normalize(row["body"]))
        if hits:
            yield dict(row, reasons=hits, aliases=aliases, unread=True)
