"""sla

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03 15:00:58.770285
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sla_policies",
        sa.Column(
            "priority",
            sa.Enum(
                "low",
                "medium",
                "high",
                name="sla_priority",
                native_enum=False,
                create_constraint=True,
                length=30,
            ),
            nullable=False,
        ),
        sa.Column("first_response_minutes", sa.Integer(), nullable=False),
        sa.Column("resolution_minutes", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("priority", name=op.f("pk_sla_policies")),
    )
    op.create_table(
        "sla_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("business_start", sa.Time(), nullable=False),
        sa.Column("business_end", sa.Time(), nullable=False),
        sa.Column("workdays", sa.JSON(), nullable=False),
        sa.Column("holidays", sa.JSON(), nullable=False),
        sa.Column("always_on", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sla_settings")),
    )
    op.add_column("tickets", sa.Column("resolved_by_id", sa.Integer(), nullable=True))
    op.add_column("tickets", sa.Column("sla_first_response_target", sa.Integer(), nullable=True))
    op.add_column("tickets", sa.Column("sla_resolution_target", sa.Integer(), nullable=True))
    op.add_column(
        "tickets", sa.Column("first_response_due_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "tickets", sa.Column("resolution_due_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("tickets", sa.Column("sla_paused_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "tickets", sa.Column("sla_paused_minutes", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "tickets", sa.Column("first_response_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("tickets", sa.Column("first_response_by_id", sa.Integer(), nullable=True))
    op.add_column("tickets", sa.Column("first_response_minutes", sa.Integer(), nullable=True))
    op.add_column("tickets", sa.Column("resolution_minutes", sa.Integer(), nullable=True))
    op.create_index("ix_tickets_first_response_at", "tickets", ["first_response_at"], unique=False)
    op.create_index("ix_tickets_resolved_at", "tickets", ["resolved_at"], unique=False)
    op.create_foreign_key(
        op.f("fk_tickets_resolved_by_id_users"), "tickets", "users", ["resolved_by_id"], ["id"]
    )
    op.create_foreign_key(
        op.f("fk_tickets_first_response_by_id_users"),
        "tickets",
        "users",
        ["first_response_by_id"],
        ["id"],
    )

    # Políticas padrão (minutos úteis): Alta 1h/8h, Média 4h/24h (3 dias úteis), Baixa 8h/40h
    policies = sa.table(
        "sla_policies",
        sa.column("priority", sa.String),
        sa.column("first_response_minutes", sa.Integer),
        sa.column("resolution_minutes", sa.Integer),
    )
    op.bulk_insert(
        policies,
        [
            {"priority": "high", "first_response_minutes": 60, "resolution_minutes": 480},
            {"priority": "medium", "first_response_minutes": 240, "resolution_minutes": 1440},
            {"priority": "low", "first_response_minutes": 480, "resolution_minutes": 2400},
        ],
    )
    op.execute(
        "INSERT INTO sla_settings "
        "(id, business_start, business_end, workdays, holidays, always_on) "
        "VALUES (1, '08:00', '18:00', '[0, 1, 2, 3, 4]', '[]', false)"
    )
    # Chamados antigos ficam sem prazo de SLA, mas ganham "resolvido por" a partir da auditoria
    op.execute(
        """
        UPDATE tickets t SET resolved_by_id = e.actor_id
        FROM (
            SELECT DISTINCT ON (ticket_id) ticket_id, actor_id
            FROM ticket_events
            WHERE type = 'status_changed' AND to_value IN ('resolved', 'closed')
            ORDER BY ticket_id, created_at DESC, id DESC
        ) e
        WHERE e.ticket_id = t.id AND t.resolved_at IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_tickets_first_response_by_id_users"), "tickets", type_="foreignkey")
    op.drop_constraint(op.f("fk_tickets_resolved_by_id_users"), "tickets", type_="foreignkey")
    op.drop_index("ix_tickets_resolved_at", table_name="tickets")
    op.drop_index("ix_tickets_first_response_at", table_name="tickets")
    op.drop_column("tickets", "resolution_minutes")
    op.drop_column("tickets", "first_response_minutes")
    op.drop_column("tickets", "first_response_by_id")
    op.drop_column("tickets", "first_response_at")
    op.drop_column("tickets", "sla_paused_minutes")
    op.drop_column("tickets", "sla_paused_at")
    op.drop_column("tickets", "resolution_due_at")
    op.drop_column("tickets", "first_response_due_at")
    op.drop_column("tickets", "sla_resolution_target")
    op.drop_column("tickets", "sla_first_response_target")
    op.drop_column("tickets", "resolved_by_id")
    op.drop_table("sla_settings")
    op.drop_table("sla_policies")
