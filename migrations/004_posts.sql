CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    expected_subject TEXT,
    expected_category TEXT,
    label_images TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE post_vectors (
    post_id INTEGER PRIMARY KEY REFERENCES posts(id) ON DELETE CASCADE,
    vector TEXT NOT NULL,
    model TEXT NOT NULL,
    dims INTEGER NOT NULL
);

-- Rebuild ai_calls: allow kind = 'text' and add post_id.
-- (SQLite can't edit a CHECK constraint in place.)
CREATE TABLE ai_calls_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('vision', 'embedding', 'text')),
    model TEXT NOT NULL,
    image_id INTEGER REFERENCES images(id) ON DELETE SET NULL,
    post_id INTEGER REFERENCES posts(id) ON DELETE SET NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    cost_micro_usd INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO ai_calls_new (id, kind, model, image_id, input_tokens, output_tokens, cost_micro_usd, created_at)
    SELECT id, kind, model, image_id, input_tokens, output_tokens, cost_micro_usd, created_at FROM ai_calls;
DROP TABLE ai_calls;
ALTER TABLE ai_calls_new RENAME TO ai_calls;
CREATE INDEX idx_ai_calls_created ON ai_calls(created_at);