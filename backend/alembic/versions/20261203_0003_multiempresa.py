"""multiempresa: tenants, plataforma, tenant_id e Row-Level Security

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03

Dados existentes passam a pertencer à empresa padrão "sonand" (id 1).
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.core.config import get_settings

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = [
    "users",
    "tickets",
    "ticket_messages",
    "ticket_attachments",
    "ticket_events",
    "sla_policies",
    "sla_settings",
]
RLS_TABLES = [*TENANT_TABLES, "ticket_counters"]
# Sem empresa definida na sessão, NULLIF(...) vira NULL e nenhuma linha passa.
TENANT_EXPR = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int"


def _app_role() -> str:
    role = get_settings().app_db_role
    if not role.replace("_", "").isalnum():
        raise ValueError("APP_DB_ROLE inválido")
    return role


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("slug", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("ticket_prefix", sa.String(length=6), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "active",
                "suspended",
                name="tenant_status",
                native_enum=False,
                create_constraint=True,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("entra_tenant_id", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tenants")),
        sa.UniqueConstraint("slug", name=op.f("uq_tenants_slug")),
        sa.UniqueConstraint("entra_tenant_id", name=op.f("uq_tenants_entra_tenant_id")),
    )
    op.create_table(
        "platform_users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("failed_logins", sa.Integer(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_platform_users")),
        sa.UniqueConstraint("email", name=op.f("uq_platform_users_email")),
    )
    # Empresa padrão: a própria TI da Sonand, dona dos dados criados antes da multiempresa
    op.execute(
        "INSERT INTO tenants (id, slug, name, ticket_prefix, status) "
        "VALUES (1, 'sonand', 'Sonand', 'SON', 'active')"
    )
    op.execute("SELECT setval(pg_get_serial_sequence('tenants', 'id'), 1)")

    for table in TENANT_TABLES:
        op.add_column(table, sa.Column("tenant_id", sa.Integer(), nullable=True))
        op.execute(f"UPDATE {table} SET tenant_id = 1")
        op.alter_column(table, "tenant_id", nullable=False)
        op.create_foreign_key(
            op.f(f"fk_{table}_tenant_id_tenants"),
            table,
            "tenants",
            ["tenant_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.create_index(op.f(f"ix_{table}_tenant_id"), table, ["tenant_id"])

    # users: unicidade por empresa + login por senha/convite
    op.drop_constraint("uq_users_email", "users", type_="unique")
    op.drop_constraint("uq_users_external_id", "users", type_="unique")
    op.create_unique_constraint("uq_users_tenant_email", "users", ["tenant_id", "email"])
    op.create_unique_constraint(
        "uq_users_tenant_external_id", "users", ["tenant_id", "external_id"]
    )
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("invite_token_hash", sa.String(length=64), nullable=True))
    op.add_column(
        "users", sa.Column("invite_expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users", sa.Column("failed_logins", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint(op.f("uq_users_invite_token_hash"), "users", ["invite_token_hash"])

    # tickets: numeração por empresa
    op.create_table(
        "ticket_counters",
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            name=op.f("fk_ticket_counters_tenant_id_tenants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("tenant_id", name="pk_ticket_counters"),
    )
    op.create_index(op.f("ix_ticket_counters_tenant_id"), "ticket_counters", ["tenant_id"])
    op.execute(
        "INSERT INTO ticket_counters (tenant_id, last_number) "
        "SELECT 1, COALESCE(MAX(number), 0) FROM tickets"
    )
    op.drop_constraint("uq_tickets_number", "tickets", type_="unique")
    op.alter_column("tickets", "number", server_default=None)
    op.execute("DROP SEQUENCE ticket_number_seq")
    op.create_unique_constraint("uq_tickets_tenant_number", "tickets", ["tenant_id", "number"])

    # SLA: configuração por empresa
    op.drop_constraint("pk_sla_policies", "sla_policies", type_="primary")
    op.create_primary_key("pk_sla_policies", "sla_policies", ["tenant_id", "priority"])
    op.drop_constraint("pk_sla_settings", "sla_settings", type_="primary")
    op.drop_column("sla_settings", "id")
    op.create_primary_key("pk_sla_settings", "sla_settings", ["tenant_id"])

    # Row-Level Security: o papel da aplicação só enxerga a empresa da sessão
    for table in RLS_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} "
            f"USING ({TENANT_EXPR}) WITH CHECK ({TENANT_EXPR})"
        )

    role = _app_role()
    op.execute(
        f"""
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
            GRANT USAGE ON SCHEMA public TO {role};
            GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {role};
            GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {role};
            REVOKE ALL ON alembic_version FROM {role};
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {role};
            ALTER DEFAULT PRIVILEGES IN SCHEMA public
              GRANT USAGE, SELECT ON SEQUENCES TO {role};
          ELSE
            RAISE WARNING 'Papel % não existe: crie-o e rode as migrations de novo', '{role}';
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    """Volta a uma única empresa. Só é seguro com dados de uma empresa (a padrão)."""
    for table in RLS_TABLES:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")

    op.drop_constraint("pk_sla_settings", "sla_settings", type_="primary")
    op.add_column("sla_settings", sa.Column("id", sa.Integer(), nullable=True))
    op.execute("UPDATE sla_settings SET id = 1 WHERE tenant_id = 1")
    op.execute("DELETE FROM sla_settings WHERE id IS NULL")
    op.alter_column("sla_settings", "id", nullable=False)
    op.create_primary_key("pk_sla_settings", "sla_settings", ["id"])
    op.execute("DELETE FROM sla_policies WHERE tenant_id <> 1")
    op.drop_constraint("pk_sla_policies", "sla_policies", type_="primary")
    op.create_primary_key("pk_sla_policies", "sla_policies", ["priority"])

    op.drop_constraint("uq_tickets_tenant_number", "tickets", type_="unique")
    op.execute("CREATE SEQUENCE ticket_number_seq START 1")
    op.execute("SELECT setval('ticket_number_seq', GREATEST((SELECT MAX(number) FROM tickets), 1))")
    op.alter_column("tickets", "number", server_default=sa.text("nextval('ticket_number_seq')"))
    op.create_unique_constraint("uq_tickets_number", "tickets", ["number"])
    op.drop_index(op.f("ix_ticket_counters_tenant_id"), table_name="ticket_counters")
    op.drop_table("ticket_counters")

    op.drop_constraint(op.f("uq_users_invite_token_hash"), "users", type_="unique")
    for col in (
        "locked_until",
        "failed_logins",
        "invite_expires_at",
        "invite_token_hash",
        "password_hash",
    ):
        op.drop_column("users", col)
    op.drop_constraint("uq_users_tenant_external_id", "users", type_="unique")
    op.drop_constraint("uq_users_tenant_email", "users", type_="unique")
    op.create_unique_constraint("uq_users_external_id", "users", ["external_id"])
    op.create_unique_constraint("uq_users_email", "users", ["email"])

    for table in reversed(TENANT_TABLES):
        op.drop_index(op.f(f"ix_{table}_tenant_id"), table_name=table)
        op.drop_constraint(op.f(f"fk_{table}_tenant_id_tenants"), table, type_="foreignkey")
        op.drop_column(table, "tenant_id")

    op.drop_table("platform_users")
    op.drop_table("tenants")
