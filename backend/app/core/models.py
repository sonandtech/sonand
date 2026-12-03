"""Importa todos os models para o Alembic enxergar o metadata completo."""

from app.core.db import Base
from app.modules.acessos import models as _acessos  # noqa: F401
from app.modules.contas import models as _contas  # noqa: F401
from app.modules.dashboards import models as _dashboards  # noqa: F401
from app.modules.departments import models as _departments  # noqa: F401
from app.modules.estoque import models as _estoque  # noqa: F401
from app.modules.integrations import models as _integrations  # noqa: F401
from app.modules.platform import models as _platform  # noqa: F401
from app.modules.tickets import models as _tickets  # noqa: F401
from app.modules.users import models as _users  # noqa: F401

__all__ = ["Base"]
