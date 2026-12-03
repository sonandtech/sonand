"""uso de chamados por empresa para o console (só contagens)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03 19:00:00
"""

from collections.abc import Sequence

from alembic import op
from app.core.config import get_settings

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION tenant_ticket_usage()
        RETURNS TABLE (tenant_id integer, open_tickets integer, tickets_30d integer)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
          SELECT t.tenant_id,
                 count(*) FILTER (WHERE t.status NOT IN ('resolved', 'closed'))::int,
                 count(*) FILTER (WHERE t.created_at >= now() - interval '30 days')::int
            FROM tickets t
           GROUP BY t.tenant_id
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tenant_ticket_usage() FROM PUBLIC")
    role = get_settings().app_db_role
    op.execute(
        f"""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
            GRANT EXECUTE ON FUNCTION tenant_ticket_usage() TO {role};
          END IF;
        END $$
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_ticket_usage()")
