PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(
 name TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
 token TEXT PRIMARY KEY, name TEXT REFERENCES users, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS circles(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, owner TEXT REFERENCES users, invite TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS members(
 circle TEXT REFERENCES circles, name TEXT REFERENCES users, PRIMARY KEY(circle,name));
CREATE TABLE IF NOT EXISTS posts(
 id TEXT PRIMARY KEY, circle TEXT, author TEXT, kind TEXT, topic TEXT, body TEXT,
 engine TEXT, published INTEGER, FOREIGN KEY(circle,author) REFERENCES members(circle,name));
CREATE INDEX IF NOT EXISTS timeline ON posts(circle,published DESC);
CREATE TABLE IF NOT EXISTS intros(
 id TEXT PRIMARY KEY, post TEXT REFERENCES posts ON DELETE CASCADE,
 guest TEXT REFERENCES users, state TEXT DEFAULT 'pending', UNIQUE(post,guest));
CREATE TABLE IF NOT EXISTS messages(
 intro TEXT REFERENCES intros ON DELETE CASCADE, author TEXT REFERENCES users,
 body TEXT, created INTEGER);
CREATE INDEX IF NOT EXISTS thread ON messages(intro,created);

CREATE TABLE IF NOT EXISTS twin_preferences(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 seeking TEXT NOT NULL, offering TEXT NOT NULL,
 scope TEXT REFERENCES circles ON DELETE CASCADE,
 paused INTEGER NOT NULL DEFAULT 0 CHECK(paused IN (0,1)),
 expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS twin_hidden(
 owner TEXT REFERENCES twin_preferences ON DELETE CASCADE,
 post TEXT REFERENCES posts ON DELETE CASCADE,
 PRIMARY KEY(owner,post));
CREATE INDEX IF NOT EXISTS intro_guest ON intros(guest,post);

CREATE TABLE IF NOT EXISTS twin_watch(
 owner TEXT PRIMARY KEY REFERENCES twin_preferences(owner) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS twin_alerts(
 owner TEXT NOT NULL REFERENCES twin_watch(owner) ON DELETE CASCADE,
 post TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
 PRIMARY KEY(owner,post));
CREATE INDEX IF NOT EXISTS alerts_by_post ON twin_alerts(post);
