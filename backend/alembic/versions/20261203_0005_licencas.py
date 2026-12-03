"""licencas: tenants.max_users e contagem agregada de usuários para o console

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03 18:30:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.core.config import get_settings

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("max_users", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_tenants_max_users_non_negative"), "tenants", "max_users >= 0"
    )

    # O console roda sem empresa definida e o RLS esconde a tabela users. Esta função
    # (do dono das tabelas, SECURITY DEFINER) expõe SÓ as contagens por empresa.
    op.execute(
        """
        CREATE FUNCTION tenant_seat_usage()
        RETURNS TABLE (tenant_id integer, active_users integer, admins integer)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
          SELECT u.tenant_id,
                 count(*)::int,
                 count(*) FILTER (WHERE u.role = 'admin')::int
            FROM users u
           WHERE u.is_active
           GROUP BY u.tenant_id
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION tenant_seat_usage() FROM PUBLIC")
    role = get_settings().app_db_role
    op.execute(
        f"""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
            GRANT EXECUTE ON FUNCTION tenant_seat_usage() TO {role};
          END IF;
        END $$
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_seat_usage()")
    op.drop_constraint(op.f("ck_tenants_max_users_non_negative"), "tenants", type_="check")
    op.drop_column("tenants", "max_users")
