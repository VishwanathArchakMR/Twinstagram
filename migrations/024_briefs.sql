CREATE TABLE twin_briefs(
 owner TEXT PRIMARY KEY REFERENCES users(name) ON DELETE CASCADE,
 circle TEXT NOT NULL, card TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('Offer','Request')),
 revision TEXT NOT NULL, expires INTEGER NOT NULL, due INTEGER NOT NULL,
 refreshed INTEGER, engine TEXT,
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX brief_due ON twin_briefs(due);
CREATE TABLE brief_items(
 owner TEXT NOT NULL REFERENCES twin_briefs(owner) ON DELETE CASCADE,
 post TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
 position INTEGER, reason TEXT, vote INTEGER NOT NULL DEFAULT 0 CHECK(vote IN (-1,0,1)),
 PRIMARY KEY(owner,post));
CREATE INDEX brief_post ON brief_items(post);
