PRAGMA foreign_keys = ON;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    age INTEGER
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    sender_id INTEGER NOT NULL REFERENCES users(id),
    message TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT current_timestamp
);

-- Fictional accounts and posts for the campus board.
INSERT INTO users (username, password, age) VALUES
    ('quail', 'acorn', 19),
    ('wren', 'thistle', 21),
    ('finch', 'poppy', 18);

INSERT INTO messages (sender_id, message, created_at) VALUES
    (2, 'Anyone going to tea at the Ath?', '2026-11-23 12:10:00'),
    (1, 'See you there!', '2026-11-23 12:25:00'),
    (2, 'Meet by the Social Stairs at three.', '2026-11-23 13:05:00');
