CREATE TABLE post_photos(
 post TEXT PRIMARY KEY REFERENCES posts ON DELETE CASCADE,
 owner TEXT REFERENCES users ON DELETE CASCADE, photo TEXT NOT NULL REFERENCES uploads ON DELETE CASCADE,
 alt TEXT NOT NULL);
CREATE TABLE portraits(
 owner TEXT REFERENCES users ON DELETE CASCADE, slot TEXT NOT NULL,
 photo TEXT NOT NULL REFERENCES uploads ON DELETE CASCADE, PRIMARY KEY(owner,slot));
CREATE TABLE applications(
 owner TEXT REFERENCES users ON DELETE CASCADE, role TEXT REFERENCES opportunities ON DELETE CASCADE,
 status TEXT NOT NULL, notes TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(owner,role));
CREATE TABLE visits(
 owner TEXT REFERENCES users ON DELETE CASCADE, day INTEGER NOT NULL, PRIMARY KEY(owner,day));
CREATE INDEX visits_day ON visits(day);
CREATE TABLE tickets(
 id TEXT PRIMARY KEY, owner TEXT REFERENCES users ON DELETE CASCADE, category TEXT NOT NULL,
 body TEXT NOT NULL, created INTEGER NOT NULL, state TEXT NOT NULL, response TEXT NOT NULL);
CREATE INDEX ticket_queue ON tickets(state,created);
CREATE TABLE switches(feature TEXT PRIMARY KEY, percent INTEGER NOT NULL);
CREATE TABLE pulse(service TEXT PRIMARY KEY, seen INTEGER NOT NULL);
CREATE INDEX timeline_circle ON posts(circle,published DESC);
CREATE INDEX reports_by_state ON reports(state);
CREATE TABLE semantic_cache(
 memory TEXT PRIMARY KEY REFERENCES memories ON DELETE CASCADE,
 model TEXT NOT NULL, embedding TEXT NOT NULL);
CREATE TABLE directory(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 headline TEXT NOT NULL,bio TEXT NOT NULL,listed INTEGER NOT NULL,hidden INTEGER NOT NULL,updated INTEGER NOT NULL);
CREATE INDEX directory_status ON directory(listed,hidden,updated);
