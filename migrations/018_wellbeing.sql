ALTER TABLE moods ADD COLUMN energy TEXT;
ALTER TABLE moods ADD COLUMN need TEXT;
CREATE TABLE wellbeing_plans(
 owner TEXT PRIMARY KEY REFERENCES wellness ON DELETE CASCADE,
 goal TEXT NOT NULL, minutes INTEGER NOT NULL, adaptive INTEGER NOT NULL,
 reminder INTEGER NOT NULL);
CREATE TABLE wellbeing_feedback(
 owner TEXT REFERENCES wellbeing_plans ON DELETE CASCADE,
 suggestion TEXT NOT NULL, rating TEXT NOT NULL, PRIMARY KEY(owner,suggestion));
