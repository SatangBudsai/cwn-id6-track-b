-- SupportTriage schema (DESIGN หัวข้อ 2) · รันซ้ำได้ (idempotent)
CREATE TABLE IF NOT EXISTS users (
  id            serial PRIMARY KEY,
  username      text NOT NULL UNIQUE,
  password_hash text NOT NULL,
  role          text NOT NULL CHECK (role IN ('submitter','reviewer','admin')),
  unit          text CHECK (unit IS NULL OR unit IN ('U1','U2'))
);

CREATE TABLE IF NOT EXISTS batches (
  id           bigserial PRIMARY KEY,
  submitted_by int NOT NULL REFERENCES users(id),
  unit         text NOT NULL,
  urgent       boolean NOT NULL DEFAULT false,
  item_count   int NOT NULL CHECK (item_count > 0),
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS items (
  id              bigserial PRIMARY KEY,
  batch_id        bigint NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
  item_name       text NOT NULL DEFAULT '',   -- ลำดับของข้อความในชุด (เริ่ม 1) เก็บเป็นข้อความ
  unit            text NOT NULL,
  urgent          boolean NOT NULL DEFAULT false,
  message         text NOT NULL,
  draft           text NOT NULL DEFAULT '',
  ttft_ms         int,
  status          text NOT NULL DEFAULT 'QUEUED'
                  CHECK (status IN ('QUEUED','PROCESSING','OK','WARN','ALERT','INVALID','ERROR','OVERRIDDEN')),
  original_status text,
  seq             int,
  attempts        int NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 3),
  upstream        text,
  request_id      text,
  raw             jsonb,
  answer          jsonb,
  error           text,
  submitted_at    timestamptz NOT NULL DEFAULT now(),
  picked_at       timestamptz,
  finished_at     timestamptz
);

CREATE INDEX IF NOT EXISTS items_status_urgent_submitted_idx ON items (status, urgent, submitted_at, id);
CREATE INDEX IF NOT EXISTS items_unit_submitted_idx          ON items (unit, submitted_at);
CREATE INDEX IF NOT EXISTS items_batch_idx                   ON items (batch_id);

CREATE TABLE IF NOT EXISTS overrides (
  id          bigserial PRIMARY KEY,
  item_id     bigint NOT NULL REFERENCES items(id) ON DELETE CASCADE,
  reviewer_id int NOT NULL REFERENCES users(id),
  from_status text NOT NULL,
  to_status   text NOT NULL,
  reason      text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS overrides_item_idx ON overrides (item_id);

CREATE TABLE IF NOT EXISTS dispatcher_state (
  id            int PRIMARY KEY CHECK (id = 1),
  paused        boolean NOT NULL DEFAULT false,
  last_seq      int NOT NULL DEFAULT 0,
  urgent_streak int NOT NULL DEFAULT 0
);
INSERT INTO dispatcher_state (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS upstream_stats (
  upstream      text PRIMARY KEY,
  answer_count  int NOT NULL DEFAULT 0,
  last_ok_at    timestamptz,
  last_fail_at  timestamptz
);
