CREATE TABLE trial_options(
 owner TEXT PRIMARY KEY REFERENCES trials(owner) ON DELETE CASCADE,
 recurring INTEGER NOT NULL DEFAULT 0,
 metered INTEGER NOT NULL DEFAULT 0);
CREATE TABLE creator_credits(
 owner TEXT NOT NULL REFERENCES trials(owner) ON DELETE CASCADE,
 post TEXT NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
 amount INTEGER NOT NULL CHECK(amount=5),
 created BIGINT NOT NULL, PRIMARY KEY(owner,post));
CREATE INDEX credit_post ON creator_credits(post);
CREATE TABLE recovery_addresses(
 owner TEXT PRIMARY KEY REFERENCES users(name) ON DELETE CASCADE,
 address TEXT NOT NULL);
CREATE TABLE mail_tokens(
 owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
 purpose TEXT NOT NULL CHECK(purpose IN ('verify','reset')),
 address TEXT NOT NULL, fingerprint TEXT NOT NULL, expires BIGINT NOT NULL,
 PRIMARY KEY(owner,purpose));
CREATE INDEX mail_expiry ON mail_tokens(expires);
