CREATE TABLE careers(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 headline TEXT NOT NULL, skills TEXT NOT NULL, seeking TEXT NOT NULL,
 goal TEXT NOT NULL, visible INTEGER NOT NULL);
CREATE TABLE portfolio(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES careers ON DELETE CASCADE,
 title TEXT NOT NULL, claim TEXT NOT NULL, link TEXT NOT NULL);
CREATE INDEX portfolio_by_owner ON portfolio(owner);
CREATE TABLE opportunities(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, circle TEXT NOT NULL,
 title TEXT NOT NULL, company TEXT NOT NULL, kind TEXT NOT NULL, skills TEXT NOT NULL,
 link TEXT NOT NULL, expires INTEGER NOT NULL,
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX open_roles ON opportunities(circle,expires);
CREATE TABLE workspaces(
 id TEXT PRIMARY KEY, circle TEXT NOT NULL, creator TEXT NOT NULL, peer TEXT NOT NULL,
 title TEXT NOT NULL, goal TEXT NOT NULL, state TEXT NOT NULL, outcome TEXT, proposer TEXT,
 FOREIGN KEY(circle,creator) REFERENCES members(circle,name) ON DELETE CASCADE,
 FOREIGN KEY(circle,peer) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE TABLE work_items(
 id TEXT PRIMARY KEY, project TEXT NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 author TEXT NOT NULL, task TEXT NOT NULL, done INTEGER NOT NULL, created INTEGER NOT NULL);
CREATE INDEX work_by_project ON work_items(project,created);
CREATE TABLE wellness(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE, calm INTEGER NOT NULL,
 wearable INTEGER NOT NULL DEFAULT 0);
CREATE TABLE moods(
 owner TEXT REFERENCES wellness ON DELETE CASCADE, day TEXT, feeling TEXT NOT NULL,
 PRIMARY KEY(owner,day));
CREATE TABLE activity_imports(
 owner TEXT REFERENCES wellness ON DELETE CASCADE, day TEXT, steps INTEGER NOT NULL,
 PRIMARY KEY(owner,day));
CREATE TABLE encouragement(
 owner TEXT REFERENCES wellness ON DELETE CASCADE, topic TEXT, phrase TEXT NOT NULL,
 created INTEGER NOT NULL, PRIMARY KEY(owner,topic));
