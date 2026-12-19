CREATE TABLE IF NOT EXISTS fojas.case_source_evidence (
    organization_id uuid NOT NULL,
    expediente_id uuid NOT NULL,
    institution text NOT NULL CHECK (institution IN ('sii', 'cbr_buin')),
    observed_at timestamptz NOT NULL,
    flow_version text CHECK (flow_version ~ '^[0-9]{1,3}(\.[0-9]{1,3}){0,2}$'),
    status text NOT NULL CHECK (status IN (
        'ok', 'not_found', 'manual_required', 'source_unavailable', 'layout_changed'
    )),
    version text NOT NULL CHECK (version ~ '^[a-f0-9]{64}$'),
    amount_clp bigint CHECK (amount_clp >= 0),
    period text CHECK (char_length(period) BETWEEN 1 AND 40),
    document_id uuid,
    document_version_id uuid,
    PRIMARY KEY (organization_id, expediente_id, institution, observed_at),
    FOREIGN KEY (organization_id, expediente_id) REFERENCES fojas.expediente (organization_id, id),
    FOREIGN KEY (organization_id, expediente_id, document_id, document_version_id)
        REFERENCES fojas.document_version (organization_id, expediente_id, document_id, id),
    CHECK ((document_id IS NULL) = (institution = 'sii')),
    CHECK ((document_version_id IS NULL) = (institution = 'sii')),
    CHECK ((amount_clp IS NOT NULL) = (institution = 'sii' AND status = 'ok')),
    CHECK (period IS NULL OR amount_clp IS NOT NULL),
    CHECK (flow_version IS NOT NULL OR (institution = 'sii' AND status = 'source_unavailable'))
);

ALTER TABLE fojas.case_source_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE fojas.case_source_evidence FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS case_source_reader ON fojas.case_source_evidence;
CREATE POLICY case_source_reader ON fojas.case_source_evidence FOR SELECT TO cn00_reader USING (
    organization_id::text = pre_rag.session_tenant()
    AND expediente_id::text = pre_rag.session_case()
);
DROP POLICY IF EXISTS case_assessment_writer ON fojas.case_source_evidence;
CREATE POLICY case_assessment_writer ON fojas.case_source_evidence TO cn00_api USING (
    institution = 'sii' AND organization_id::text = pre_rag.session_tenant()
    AND expediente_id::text = pre_rag.session_case()
) WITH CHECK (
    institution = 'sii' AND organization_id::text = pre_rag.session_tenant()
    AND expediente_id::text = pre_rag.session_case()
);

REVOKE ALL ON fojas.case_source_evidence FROM PUBLIC;
GRANT SELECT ON fojas.case_source_evidence TO cn00_reader;
GRANT SELECT, INSERT ON fojas.case_source_evidence TO cn00_api;
GRANT USAGE ON SCHEMA pre_rag TO cn00_api;
GRANT EXECUTE ON FUNCTION pre_rag.session_tenant(), pre_rag.session_case() TO cn00_api;
