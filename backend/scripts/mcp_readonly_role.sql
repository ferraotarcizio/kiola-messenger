-- Read-only database role used by the Postgres MCP server (see .kiro/settings/mcp.json).
-- Local development only. Run once as the database owner:
--   docker exec -i kiola-database psql -U kiola -d kiola < backend/scripts/mcp_readonly_role.sql

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mcp_readonly') THEN
        CREATE ROLE mcp_readonly LOGIN PASSWORD 'mcp_readonly';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE kiola TO mcp_readonly;
GRANT USAGE ON SCHEMA public TO mcp_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO mcp_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO mcp_readonly;

-- Hide secrets from the agent: no password hashes, verification codes or invitation tokens.
REVOKE SELECT ON users, verifications, invitations FROM mcp_readonly;
GRANT SELECT (id, full_name, email, contact, is_active, is_verified, created_at, updated_at)
    ON users TO mcp_readonly;
