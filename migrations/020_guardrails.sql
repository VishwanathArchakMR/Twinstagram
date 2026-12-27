CREATE TABLE restrictions(
 owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE,
 capability TEXT NOT NULL CHECK(capability IN ('models','automation','requests','followers')),
 PRIMARY KEY(owner,capability));
ALTER TABLE reports ADD COLUMN submitted_at BIGINT NOT NULL DEFAULT 0;
ALTER TABLE reports ADD COLUMN decision TEXT;
ALTER TABLE reports ADD COLUMN resolution TEXT;
CREATE INDEX review_queue ON reports(state,post);
CREATE INDEX comment_burst ON comments(owner,created);
