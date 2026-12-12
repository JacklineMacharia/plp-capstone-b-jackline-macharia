-- PesaPap capstone schema (SQLite). Primary keys (PK) and foreign keys (FK) are declared here.
-- Dates are stored as ISO text, YYYY-MM-DD.

CREATE TABLE channels (
    acquisition_channel  TEXT PRIMARY KEY,                       -- PK
    cost_per_signup_kes  REAL NOT NULL                           -- ASSUMPTION: marketing cost per sign-up
);

CREATE TABLE products (
    product   TEXT PRIMARY KEY,                                  -- PK
    category  TEXT NOT NULL,
    fee_pct   REAL NOT NULL                                      -- ASSUMPTION: share of the amount PesaPap earns
);

CREATE TABLE users (
    user_id              INTEGER PRIMARY KEY,                    -- PK, internal ID (never published)
    user_key             TEXT NOT NULL,                          -- keyed hash of the phone number (pseudonym)
    signup_date          TEXT,
    county               TEXT NOT NULL,                          -- 'Unknown' where it was missing
    acquisition_channel  TEXT NOT NULL REFERENCES channels (acquisition_channel),   -- FK
    county_missing       INTEGER NOT NULL,
    phone_valid          INTEGER NOT NULL,
    shared_phone         INTEGER NOT NULL
);

CREATE TABLE transactions (
    txn_id      INTEGER PRIMARY KEY,                             -- PK
    user_id     INTEGER NOT NULL REFERENCES users (user_id),     -- FK
    txn_date    TEXT NOT NULL,
    product     TEXT NOT NULL REFERENCES products (product),     -- FK
    amount      REAL NOT NULL,                                   -- KES
    status      TEXT NOT NULL CHECK (status IN ('Success', 'Failed')),
    is_outlier  INTEGER NOT NULL
);

CREATE TABLE rejected_transactions (                             -- quarantine: rows removed by cleaning
    txn_id         INTEGER,
    user_id        INTEGER,
    txn_date       TEXT,
    product        TEXT,
    amount         REAL,
    status         TEXT,
    reject_reason  TEXT NOT NULL
);

CREATE INDEX idx_txn_user ON transactions (user_id);
CREATE INDEX idx_txn_date ON transactions (txn_date);
