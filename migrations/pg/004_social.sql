CREATE TABLE profiles(owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE, display TEXT NOT NULL, bio TEXT NOT NULL);
CREATE TABLE following(owner TEXT REFERENCES users ON DELETE CASCADE, target TEXT REFERENCES users ON DELETE CASCADE, PRIMARY KEY(owner,target));
CREATE TABLE friendships(sender TEXT REFERENCES users ON DELETE CASCADE, recipient TEXT REFERENCES users ON DELETE CASCADE, status TEXT NOT NULL, PRIMARY KEY(sender,recipient));
CREATE TABLE moments(post TEXT PRIMARY KEY REFERENCES posts ON DELETE CASCADE, starts BIGINT, expires BIGINT);
CREATE TABLE comments(id TEXT PRIMARY KEY, post TEXT REFERENCES posts ON DELETE CASCADE, owner TEXT REFERENCES users ON DELETE CASCADE, body TEXT NOT NULL, created BIGINT NOT NULL);
CREATE INDEX comment_post ON comments(post,created);
CREATE TABLE reactions(post TEXT REFERENCES posts ON DELETE CASCADE, owner TEXT REFERENCES users ON DELETE CASCADE, emoji TEXT NOT NULL, PRIMARY KEY(post,owner));
CREATE TABLE saved(post TEXT REFERENCES posts ON DELETE CASCADE, owner TEXT REFERENCES users ON DELETE CASCADE, folder TEXT NOT NULL, PRIMARY KEY(post,owner));
CREATE TABLE attendance(post TEXT REFERENCES posts ON DELETE CASCADE, owner TEXT REFERENCES users ON DELETE CASCADE, PRIMARY KEY(post,owner));
DROP VIEW visible_posts;
CREATE VIEW visible_posts AS SELECT * FROM posts WHERE published IS NOT NULL
 AND NOT EXISTS (SELECT 1 FROM reports r WHERE r.post=posts.id AND r.state IN ('hidden','appealed','upheld'))
 AND NOT EXISTS (SELECT 1 FROM moments m WHERE m.post=posts.id AND m.expires<=floor(extract(epoch from statement_timestamp()))::bigint);
