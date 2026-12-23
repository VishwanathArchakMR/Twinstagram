CREATE TABLE alert_jobs(
 owner TEXT NOT NULL REFERENCES twin_watch(owner) ON DELETE CASCADE,
 post TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
 attempts BIGINT NOT NULL DEFAULT 0, due BIGINT NOT NULL DEFAULT 0,
 PRIMARY KEY(owner,post)
);
CREATE INDEX jobs_due ON alert_jobs(due,attempts);
CREATE TABLE uploads(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
 mime TEXT NOT NULL, bytes BIGINT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
 created BIGINT NOT NULL DEFAULT (floor(extract(epoch from now()))::bigint));
