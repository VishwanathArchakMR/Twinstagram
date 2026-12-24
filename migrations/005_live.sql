CREATE TABLE live_messages(
 seq INTEGER PRIMARY KEY AUTOINCREMENT,
 room TEXT NOT NULL,
 intro TEXT REFERENCES intros ON DELETE CASCADE,
 circle TEXT REFERENCES circles ON DELETE CASCADE,
 author TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
 nonce TEXT NOT NULL, body TEXT NOT NULL, created INTEGER NOT NULL,
 filename TEXT, mime TEXT, payload TEXT,
 UNIQUE(room,author,nonce),
 CHECK((intro IS NULL) <> (circle IS NULL)),
 FOREIGN KEY(circle,author) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX live_room ON live_messages(room,seq);
CREATE TABLE chat_presence(
 room TEXT, owner TEXT REFERENCES users ON DELETE CASCADE,
 typing_until INTEGER DEFAULT 0, seen INTEGER DEFAULT 0, PRIMARY KEY(room,owner));
CREATE TABLE call_signals(
 id TEXT PRIMARY KEY, call_id TEXT NOT NULL, intro TEXT REFERENCES intros ON DELETE CASCADE,
 author TEXT REFERENCES users ON DELETE CASCADE, body TEXT, expires INTEGER);
CREATE TABLE push_devices(
 endpoint TEXT PRIMARY KEY, token TEXT REFERENCES sessions ON DELETE CASCADE, keys_json TEXT);
