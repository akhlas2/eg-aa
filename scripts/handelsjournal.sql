-- Rohdaten als Text erhalten den exakten Inhalt bei Wiederholungen.
CREATE TABLE IF NOT EXISTS handelsauftraege (
    id text PRIMARY KEY, eg text NOT NULL, tag text NOT NULL,
    methode text NOT NULL CHECK (methode IN ('POST','PUT','DELETE')),
    pfad text NOT NULL, body text, status text NOT NULL, position text,
    zeit text NOT NULL DEFAULT to_char(current_timestamp AT TIME ZONE 'UTC','YYYY-MM-DD HH24:MI:SS')
);
CREATE TABLE IF NOT EXISTS handelszuteilungen (
    plattform text NOT NULL, position text NOT NULL, daten text NOT NULL,
    PRIMARY KEY (plattform, position)
);
CREATE TABLE IF NOT EXISTS handelsbuchungen (
    plattform text NOT NULL, id text NOT NULL, position text NOT NULL, daten text NOT NULL,
    PRIMARY KEY (plattform, id),
    FOREIGN KEY (plattform, position) REFERENCES handelszuteilungen (plattform, position)
);
