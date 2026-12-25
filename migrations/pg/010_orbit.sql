CREATE TABLE orbit_presence(
 circle TEXT, owner TEXT, token TEXT REFERENCES sessions ON DELETE CASCADE,
 cell BIGINT NOT NULL, color TEXT NOT NULL, gesture TEXT NOT NULL, expires BIGINT NOT NULL,
 PRIMARY KEY(circle,owner), FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE TABLE orbit_cards(
 id TEXT PRIMARY KEY, circle TEXT NOT NULL, owner TEXT NOT NULL, cell BIGINT NOT NULL,
 body TEXT NOT NULL, archived BIGINT NOT NULL DEFAULT 0, proof TEXT,
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX orbit_board ON orbit_cards(circle,owner);
CREATE TABLE orbit_links(
 id TEXT PRIMARY KEY, card TEXT REFERENCES orbit_cards ON DELETE CASCADE,
 token TEXT REFERENCES sessions ON DELETE CASCADE, label TEXT NOT NULL,
 digest TEXT UNIQUE NOT NULL, expires BIGINT NOT NULL);
CREATE TABLE orbit_polls(
 id TEXT PRIMARY KEY, circle TEXT NOT NULL, owner TEXT NOT NULL, question TEXT NOT NULL,
 created BIGINT NOT NULL, closed BIGINT, yes_count BIGINT, no_count BIGINT,
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX orbit_governance ON orbit_polls(circle,created);
CREATE TABLE orbit_votes(
 poll TEXT REFERENCES orbit_polls ON DELETE CASCADE, circle TEXT NOT NULL, owner TEXT NOT NULL,
 choice BIGINT NOT NULL, PRIMARY KEY(poll,owner),
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
