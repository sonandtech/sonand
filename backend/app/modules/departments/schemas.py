from pydantic import BaseModel, ConfigDict, Field, field_validator


class DepartmentRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class DepartmentOut(DepartmentRef):
    """O que qualquer pessoa vê (para escolher o setor ao abrir um chamado)."""

    description: str | None
    is_active: bool


class DepartmentAdminOut(DepartmentOut):
    member_ids: list[int]
    can_view_ids: list[int]  # setores cujos chamados os membros também veem
    open_tickets: int


def _clean(v: str | None) -> str | None:
    if v is None:
        return v
    v = " ".join(v.split())
    if not v:
        raise ValueError("Informe o nome do setor")
    return v


class DepartmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str | None = Field(None, max_length=200)
    member_ids: list[int] = Field(default_factory=list, max_length=500)
    can_view_ids: list[int] = Field(default_factory=list, max_length=200)

    _name = field_validator("name")(_clean)


class DepartmentUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    description: str | None = Field(None, max_length=200)
    is_active: bool | None = None
    member_ids: list[int] | None = Field(None, max_length=500)
    can_view_ids: list[int] | None = Field(None, max_length=200)

    _name = field_validator("name")(_clean)
