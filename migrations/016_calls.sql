CREATE TABLE call_seats(
 id TEXT PRIMARY KEY, circle TEXT NOT NULL, owner TEXT NOT NULL,
 video INTEGER NOT NULL, expires INTEGER NOT NULL,
 UNIQUE(circle,owner),
 FOREIGN KEY(circle,owner) REFERENCES members(circle,name) ON DELETE CASCADE);
CREATE INDEX seat_expiry ON call_seats(expires);
CREATE TABLE call_links(
 sender TEXT REFERENCES call_seats ON DELETE CASCADE,
 recipient TEXT REFERENCES call_seats ON DELETE CASCADE,
 kind TEXT NOT NULL, sdp TEXT NOT NULL, expires INTEGER NOT NULL,
 PRIMARY KEY(sender,recipient));
CREATE INDEX incoming_links ON call_links(recipient);
