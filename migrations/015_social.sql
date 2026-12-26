ALTER TABLE profiles ADD COLUMN focus TEXT NOT NULL DEFAULT '';
ALTER TABLE profiles ADD COLUMN accent TEXT NOT NULL DEFAULT 'Forest';
CREATE TABLE curation(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 interests TEXT NOT NULL, muted TEXT NOT NULL);
CREATE TABLE reposts(
 post TEXT REFERENCES posts ON DELETE CASCADE, owner TEXT NOT NULL,
 circle TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(post,owner),
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX repost_member ON reposts(owner,created);
CREATE TABLE circle_options(
 circle TEXT PRIMARY KEY REFERENCES circles ON DELETE CASCADE,
 guidelines TEXT NOT NULL, locked INTEGER NOT NULL, pinned TEXT REFERENCES posts ON DELETE SET NULL);
CREATE TABLE public_notes(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES directory ON DELETE CASCADE,
 body TEXT NOT NULL, created INTEGER NOT NULL);
CREATE INDEX public_stream ON public_notes(created DESC,id DESC);
CREATE INDEX public_author ON public_notes(owner,created);
CREATE INDEX feed_by_author ON posts(author,published DESC);
CREATE INDEX feed_by_kind ON posts(kind,published DESC);
CREATE INDEX feed_recent ON posts(published DESC,id DESC);
