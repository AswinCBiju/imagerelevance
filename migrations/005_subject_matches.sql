CREATE TABLE subject_matches (
    expected TEXT NOT NULL,
    detected TEXT NOT NULL,
    matches INTEGER NOT NULL CHECK (matches IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (expected, detected)
);