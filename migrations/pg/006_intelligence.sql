CREATE TABLE memory_vectors(
 memory TEXT PRIMARY KEY REFERENCES memories ON DELETE CASCADE, features TEXT NOT NULL);
CREATE TABLE twin_styles(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE, tone TEXT NOT NULL,
 samples BIGINT NOT NULL, expires BIGINT NOT NULL);
CREATE TABLE twin_pairing(
 owner TEXT PRIMARY KEY REFERENCES twin_preferences ON DELETE CASCADE, expires BIGINT NOT NULL);
CREATE TABLE twin_grants(
 id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
 intro TEXT NOT NULL REFERENCES intros ON DELETE CASCADE,
 mode TEXT NOT NULL, phrase TEXT NOT NULL, reply TEXT NOT NULL, remaining BIGINT NOT NULL,
 expires BIGINT NOT NULL, state TEXT NOT NULL);
CREATE UNIQUE INDEX one_rule ON twin_grants(owner,intro) WHERE state='active';
CREATE TABLE twin_tasks(
 id TEXT PRIMARY KEY, permission TEXT NOT NULL REFERENCES twin_grants ON DELETE CASCADE,
 source BIGINT, due BIGINT NOT NULL, UNIQUE(permission,source));
CREATE INDEX due_twin ON twin_tasks(due);
CREATE TABLE twin_receipts(
 owner TEXT REFERENCES users ON DELETE CASCADE, permission TEXT, action TEXT NOT NULL,
 created BIGINT NOT NULL, message_seq BIGINT);
CREATE INDEX receipt_owner ON twin_receipts(owner,created);
