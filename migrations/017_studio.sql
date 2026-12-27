ALTER TABLE studio_projects ADD COLUMN generation TEXT NOT NULL DEFAULT 'standard';
ALTER TABLE studio_projects ADD COLUMN pace INTEGER NOT NULL DEFAULT 3;
ALTER TABLE studio_projects ADD COLUMN motion TEXT NOT NULL DEFAULT 'Still';
ALTER TABLE studio_projects ADD COLUMN captions INTEGER NOT NULL DEFAULT 0;
ALTER TABLE studio_projects ADD COLUMN story INTEGER NOT NULL DEFAULT 0;
ALTER TABLE studio_projects ADD COLUMN render_token TEXT;
UPDATE studio_projects SET generation='image' WHERE engine='AI';
ALTER TABLE studio_projects ADD COLUMN instruction TEXT NOT NULL DEFAULT '';
