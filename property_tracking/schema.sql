CREATE TABLE fojas.property_tracking (
    id uuid PRIMARY KEY,
    organization_id uuid NOT NULL REFERENCES fojas.organization(id),
    actor_id uuid NOT NULL,
    commune text NOT NULL CHECK (length(trim(commune)) BETWEEN 1 AND 80),
    block integer NOT NULL CHECK (block > 0),
    lot integer NOT NULL CHECK (lot > 0),
    authorized boolean NOT NULL DEFAULT false,
    active boolean NOT NULL DEFAULT false,
    next_review_at timestamptz,
    last_review_at timestamptz,
    last_review_status text CHECK (last_review_status IN ('baseline', 'changed', 'unchanged', 'failed')),
    latest jsonb,
    UNIQUE (organization_id, actor_id, commune, block, lot),
    CHECK (active = (next_review_at IS NOT NULL))
);

CREATE INDEX property_tracking_due ON fojas.property_tracking (next_review_at)
    WHERE active AND authorized;

CREATE TABLE fojas.property_valuation_alert (
    tracking_id uuid NOT NULL REFERENCES fojas.property_tracking(id),
    version text NOT NULL,
    previous jsonb NOT NULL,
    current jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tracking_id, version)
);
