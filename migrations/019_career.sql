ALTER TABLE careers ADD COLUMN interests TEXT NOT NULL DEFAULT '[]';
ALTER TABLE careers ADD COLUMN hours INTEGER NOT NULL DEFAULT 0;
ALTER TABLE careers ADD COLUMN stage TEXT NOT NULL DEFAULT 'Open';
ALTER TABLE opportunities ADD COLUMN location TEXT NOT NULL DEFAULT '';
ALTER TABLE opportunities ADD COLUMN arrangement TEXT NOT NULL DEFAULT 'Unspecified';
ALTER TABLE work_items ADD COLUMN assignee TEXT;
ALTER TABLE work_items ADD COLUMN deadline TEXT;
ALTER TABLE workspaces ADD COLUMN peer_ready INTEGER NOT NULL DEFAULT 0;
UPDATE workspaces SET peer_ready=1 WHERE state<>'invited';
CREATE TABLE team_members(
 project TEXT REFERENCES workspaces ON DELETE CASCADE,
 owner TEXT REFERENCES users ON DELETE CASCADE,
 accepted INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(project,owner));
CREATE INDEX teams_by_member ON team_members(owner,project);
CREATE TABLE project_votes(
 project TEXT REFERENCES workspaces ON DELETE CASCADE,
 owner TEXT REFERENCES users ON DELETE CASCADE, PRIMARY KEY(project,owner));
CREATE VIEW workspace_roster AS
 SELECT id AS project,creator AS owner,1 AS accepted FROM workspaces
 UNION ALL SELECT id,peer,peer_ready FROM workspaces
 UNION ALL SELECT project,owner,accepted FROM team_members;
CREATE TABLE job_preferences(
 owner TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
 terms TEXT NOT NULL, kind TEXT NOT NULL, arrangement TEXT NOT NULL);
