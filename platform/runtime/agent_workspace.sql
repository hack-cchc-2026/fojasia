CREATE TABLE IF NOT EXISTS fojas.agent_workspace (
    organization_id uuid NOT NULL,
    expediente_id uuid NOT NULL,
    actor_ref uuid NOT NULL,
    state jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (organization_id, expediente_id, actor_ref),
    FOREIGN KEY (organization_id, expediente_id) REFERENCES fojas.expediente (organization_id, id)
);

ALTER TABLE fojas.agent_workspace ENABLE ROW LEVEL SECURITY;
ALTER TABLE fojas.agent_workspace FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS scoped_agent_workspace ON fojas.agent_workspace;
CREATE POLICY scoped_agent_workspace ON fojas.agent_workspace TO cn00_api
    USING (organization_id::text = pre_rag.session_tenant() AND expediente_id::text = pre_rag.session_case()
           AND actor_ref::text = current_setting('fojas.workspace_actor', true))
    WITH CHECK (organization_id::text = pre_rag.session_tenant() AND expediente_id::text = pre_rag.session_case()
                AND actor_ref::text = current_setting('fojas.workspace_actor', true));
REVOKE ALL ON fojas.agent_workspace FROM PUBLIC;
GRANT SELECT, INSERT ON fojas.agent_workspace TO cn00_api;
GRANT UPDATE (state) ON fojas.agent_workspace TO cn00_api;
