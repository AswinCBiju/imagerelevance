CREATE TABLE suggestions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    decision TEXT NOT NULL CHECK (decision IN ('match', 'no_confident_match')),
    image_filename TEXT,
    similarity REAL,
    reasons TEXT NOT NULL DEFAULT '[]',
    ranking TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    review_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TEXT
);
CREATE INDEX idx_suggestions_post ON suggestions(post_id);
CREATE INDEX idx_suggestions_status ON suggestions(status);