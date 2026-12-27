CREATE TABLE mail_dispatch(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL, purpose TEXT NOT NULL,
 payload TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
 due INTEGER NOT NULL, created INTEGER NOT NULL,
 UNIQUE(owner,purpose),
 FOREIGN KEY(owner,purpose) REFERENCES mail_tokens(owner,purpose) ON DELETE CASCADE);
CREATE INDEX dispatch_due ON mail_dispatch(due);
CREATE TABLE beta_control(
 id INTEGER PRIMARY KEY CHECK(id=1), frozen INTEGER NOT NULL CHECK(frozen IN (0,1)),
 revision INTEGER NOT NULL);
INSERT INTO beta_control VALUES(1,0,0);
