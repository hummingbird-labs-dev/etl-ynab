CREATE SCHEMA IF NOT EXISTS ynab;

CREATE TABLE IF NOT EXISTS ynab.transactions (
  id                  TEXT PRIMARY KEY,
  budget_id           TEXT NOT NULL,
  account_id          TEXT,
  account_name        TEXT,
  date                DATE,
  amount              BIGINT,           -- YNAB milliunits (1000 = 1.00)
  memo                TEXT,
  cleared             TEXT,
  approved            BOOLEAN NOT NULL DEFAULT false,
  flag_color          TEXT,
  payee_id            TEXT,
  payee_name          TEXT,
  category_id         TEXT,
  category_name       TEXT,
  transfer_account_id TEXT,
  import_id           TEXT,
  deleted             BOOLEAN NOT NULL DEFAULT false,
  raw                 JSONB,
  synced_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS transactions_budget_date_idx ON ynab.transactions (budget_id, date);
CREATE INDEX IF NOT EXISTS transactions_account_idx ON ynab.transactions (account_id);

CREATE TABLE IF NOT EXISTS ynab.subtransactions (
  id                  TEXT PRIMARY KEY,
  transaction_id      TEXT NOT NULL,
  budget_id           TEXT NOT NULL,
  amount              BIGINT,
  memo                TEXT,
  payee_id            TEXT,
  category_id         TEXT,
  transfer_account_id TEXT,
  deleted             BOOLEAN NOT NULL DEFAULT false,
  synced_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS subtransactions_tx_idx ON ynab.subtransactions (transaction_id);
