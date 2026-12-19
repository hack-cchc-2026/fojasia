CREATE TABLE IF NOT EXISTS fojas.tgr_evidence (
    organization_id uuid NOT NULL,
    expediente_id uuid NOT NULL,
    observed_at timestamptz NOT NULL,
    flow_version text NOT NULL CHECK (flow_version ~ '^[0-9]{1,3}(\.[0-9]{1,3}){0,2}$'),
    status text NOT NULL CHECK (status IN (
        'ok', 'not_found', 'manual_required', 'source_unavailable', 'layout_changed'
    )),
    version text NOT NULL CHECK (version ~ '^[a-f0-9]{64}$'),
    PRIMARY KEY (organization_id, expediente_id, observed_at),
    FOREIGN KEY (organization_id, expediente_id) REFERENCES fojas.expediente (organization_id, id)
);
ALTER TABLE fojas.tgr_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE fojas.tgr_evidence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS scoped_tgr_evidence ON fojas.tgr_evidence;
CREATE POLICY scoped_tgr_evidence ON fojas.tgr_evidence FOR SELECT USING (
    organization_id::text = pre_rag.session_tenant()
    AND expediente_id::text = pre_rag.session_case()
);
REVOKE ALL ON fojas.tgr_evidence FROM PUBLIC;
GRANT USAGE ON SCHEMA fojas TO cn00_reader;
GRANT SELECT ON fojas.tgr_evidence TO cn00_reader;
