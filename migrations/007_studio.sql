CREATE TABLE studio_projects(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
 circle TEXT NOT NULL REFERENCES circles ON DELETE CASCADE,
 subject TEXT REFERENCES users ON DELETE CASCADE, approved INTEGER,
 title TEXT NOT NULL, brief TEXT NOT NULL, alt TEXT NOT NULL, kind TEXT NOT NULL,
 look TEXT NOT NULL, start_at INTEGER NOT NULL, source_type TEXT NOT NULL,
 engine TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL,
 due INTEGER, started INTEGER, post TEXT UNIQUE REFERENCES posts ON DELETE CASCADE,
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE,
 FOREIGN KEY(circle,subject) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX studio_due ON studio_projects(state,due);
CREATE INDEX studio_owner ON studio_projects(owner,created);
CREATE INDEX studio_subject ON studio_projects(subject);
CREATE TABLE studio_assets(
 project TEXT REFERENCES studio_projects ON DELETE CASCADE, slot INTEGER NOT NULL,
 mime TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(project,slot));
