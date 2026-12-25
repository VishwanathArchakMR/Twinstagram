CREATE TABLE job_watches(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 version TEXT NOT NULL, board TEXT NOT NULL, keyword TEXT NOT NULL,
 expires INTEGER NOT NULL,due INTEGER NOT NULL,checked INTEGER,
 state TEXT NOT NULL,results TEXT NOT NULL);
CREATE INDEX watches_due ON job_watches(due);
