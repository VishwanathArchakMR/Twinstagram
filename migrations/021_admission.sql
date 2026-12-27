CREATE TABLE beta_invites(
 id TEXT PRIMARY KEY,
 issuer TEXT NOT NULL REFERENCES moderators(owner) ON DELETE CASCADE,
 fingerprint TEXT UNIQUE,
 created BIGINT NOT NULL,
 expires BIGINT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('pending','used','revoked')),
 CHECK((state='pending')=(fingerprint IS NOT NULL)));
CREATE INDEX invite_expiry ON beta_invites(expires);
CREATE INDEX invite_issuer ON beta_invites(issuer,created);
