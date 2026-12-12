-- RivalBite initial schema. Authoritative version of the sketch in docs/TDD.md section 5.

CREATE TABLE owners (
    id            serial PRIMARY KEY,
    email         text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE businesses (
    id              serial PRIMARY KEY,
    owner_id        integer NOT NULL REFERENCES owners(id) ON DELETE CASCADE,
    name            text NOT NULL,
    website         text,
    foodpanda_url   text,
    service_area_id text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX businesses_owner_idx ON businesses (owner_id);

CREATE TABLE basket_prices (
    business_id    integer NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    basket_item_id text NOT NULL,
    price_pkr      integer CHECK (price_pkr IS NULL OR price_pkr > 0),
    is_minimum     boolean NOT NULL DEFAULT false,
    source         text NOT NULL CHECK (source IN ('foodpanda', 'website', 'manual')),
    PRIMARY KEY (business_id, basket_item_id)
);

CREATE TABLE competitors (
    id                serial PRIMARY KEY,
    business_id       integer NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    name              text NOT NULL,
    foodpanda_url     text NOT NULL,
    included          boolean NOT NULL DEFAULT true,
    similarity_reason text,
    UNIQUE (business_id, foodpanda_url)
);

CREATE TABLE runs (
    id           serial PRIMARY KEY,
    business_id  integer NOT NULL REFERENCES businesses(id) ON DELETE CASCADE,
    status       text NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued', 'running', 'completed', 'failed', 'insufficient_data')),
    message      text,
    credits_used integer,
    started_at   timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz
);
CREATE INDEX runs_business_idx ON runs (business_id, started_at DESC);

CREATE TABLE run_progress (
    run_id          integer NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    competitor_name text NOT NULL,
    status          text NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'scraping', 'done', 'failed')),
    error           text,
    PRIMARY KEY (run_id, competitor_name)
);

-- Shared cache of scraped pages, keyed by source URL (public data, not per owner).
CREATE TABLE snapshots (
    id         serial PRIMARY KEY,
    source_url text NOT NULL,
    fetched_at timestamptz NOT NULL,
    data       jsonb NOT NULL,
    markdown   text
);
CREATE INDEX snapshots_url_idx ON snapshots (source_url, fetched_at DESC);

-- Which snapshots a run used; role is 'own' or 'competitor'.
CREATE TABLE run_snapshots (
    run_id      integer NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    snapshot_id integer NOT NULL REFERENCES snapshots(id) ON DELETE CASCADE,
    role        text NOT NULL CHECK (role IN ('own', 'competitor')),
    PRIMARY KEY (run_id, snapshot_id)
);

CREATE TABLE action_briefs (
    run_id       integer PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,
    generated_at timestamptz NOT NULL DEFAULT now(),
    brief        jsonb NOT NULL
);
