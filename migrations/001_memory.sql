CREATE TABLE memory_settings(
 owner TEXT PRIMARY KEY REFERENCES users(name) ON DELETE CASCADE,
 tone TEXT NOT NULL CHECK(tone IN ('Neutral','Warm','Direct','Professional')),
 paused INTEGER NOT NULL DEFAULT 0 CHECK(paused IN (0,1))
);
CREATE TABLE memories(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
 kind TEXT NOT NULL CHECK(kind IN ('Goal','Skill','Project')),
 detail TEXT NOT NULL CHECK(length(detail) BETWEEN 1 AND 180),
 scope TEXT REFERENCES circles(id) ON DELETE CASCADE,
 expires INTEGER NOT NULL, created INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX memory_owner ON memories(owner,expires);
CREATE TABLE draft_context(
 post TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
 memory TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
 PRIMARY KEY(post,memory)
);
CREATE INDEX context_memory ON draft_context(memory);
CREATE TRIGGER revoke_context BEFORE DELETE ON memories
BEGIN
 DELETE FROM posts WHERE published IS NULL AND id IN
   (SELECT post FROM draft_context WHERE memory=OLD.id);
END;
CREATE TABLE memory_events(
 owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
 action TEXT NOT NULL, created INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX memory_history ON memory_events(owner,created);
CREATE TABLE request_limits(
 bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires INTEGER NOT NULL
);
