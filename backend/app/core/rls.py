"""Helpers de migration para tabelas isoladas por empresa.

Uso em toda migration que cria tabela com `tenant_id`:

    from app.core.rls import enable_tenant_rls
    enable_tenant_rls("minha_tabela")
"""

from alembic import op

TENANT_EXPR = "tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int"


def enable_tenant_rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {table} "
        f"USING ({TENANT_EXPR}) WITH CHECK ({TENANT_EXPR})"
    )
    # Permissões do papel da aplicação vêm dos DEFAULT PRIVILEGES definidos na 0003.


def disable_tenant_rls(table: str) -> None:
    op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {table}")
