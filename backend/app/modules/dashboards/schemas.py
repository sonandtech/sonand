from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Catálogo de widgets. Os de "STAFF_ONLY" mostram dados da equipe de TI e não podem
# entrar no painel de um funcionário (a API de cada módulo também bloqueia).
WidgetType = Literal[
    "tickets_overview",
    "tickets_sla",
    "tickets_trend",
    "tickets_by_category",
    "tickets_by_priority",
    "recent_tickets",
    "my_queue",
    "inventory",
    "payables",
    "access",
    "my_access",
]
STAFF_ONLY: frozenset[str] = frozenset(
    {"tickets_overview", "tickets_sla", "my_queue", "inventory", "payables", "access"}
)
MAX_WIDGETS = 24
MAX_DASHBOARDS = 10


class Widget(BaseModel):
    id: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    type: WidgetType
    size: Literal["s", "m", "l"] = "m"  # 1/3, 2/3 ou a largura toda
    period: Literal[7, 30, 90] | None = None  # dias, nos widgets com período


def _clean_name(v: str | None) -> str | None:
    if v is None:
        return v
    v = v.strip()
    if not v:
        raise ValueError("Dê um nome ao painel")
    return v


def _unique_ids(v: list[Widget] | None) -> list[Widget] | None:
    if v is not None and len({w.id for w in v}) != len(v):
        raise ValueError("Widgets com identificador repetido")
    return v


class DashboardIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    widgets: list[Widget] = Field(default_factory=list, max_length=MAX_WIDGETS)

    _name = field_validator("name")(_clean_name)
    _widgets = field_validator("widgets")(_unique_ids)


class DashboardUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=60)
    widgets: list[Widget] | None = Field(None, max_length=MAX_WIDGETS)
    position: int | None = Field(None, ge=0)

    _name = field_validator("name")(_clean_name)
    _widgets = field_validator("widgets")(_unique_ids)


class DashboardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    widgets: list[Widget]
    position: int
    updated_at: datetime
