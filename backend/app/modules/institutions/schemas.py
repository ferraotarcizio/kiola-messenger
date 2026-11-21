"""Pydantic schemas for the institutions module."""

from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.core.pagination import PageInfo
from app.modules.institutions.enums import InstitutionType


class InstitutionRegistrationRequest(BaseModel):
    """Input payload for POST /institutions/institution-registration."""

    full_name: str
    contact: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    email: EmailStr
    password: str
    confirm_password: str
    verification_code: str
    institution_name: str
    institution_type: InstitutionType
    institution_country_id: str
    institution_description: str | None = None


class InstitutionRegistrationResponse(BaseModel):
    """Standard response envelope for the institution registration endpoint."""

    success: bool
    message: str
    local: str
    access_token: str | None = None


class OperatorInviteRequest(BaseModel):
    """Input payload for POST /institutions/operators/invite (one email or a list)."""

    email: EmailStr | list[EmailStr]


class OperatorInviteResponse(BaseModel):
    """Response envelope for the operator invitation endpoint."""

    success: bool
    message: str
    local: str
    invited: list[str] = []
    already_exists: list[str] = []


class OperatorRegistrationRequest(BaseModel):
    """Input payload for POST /institutions/operators/register."""

    token: str = Field(min_length=1, max_length=512)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    contact: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    password: str
    confirm_password: str


class OperatorRegistrationResponse(BaseModel):
    """Response envelope for the operator registration endpoint."""

    success: bool
    message: str
    local: str
    access_token: str | None = None


class OperatorStatusResponse(BaseModel):
    """Response envelope for the operator activate/deactivate endpoints."""

    success: bool
    message: str
    local: str


class OperatorItem(BaseModel):
    """One operator of an institution, as returned by GET /institutions/operators."""

    user_id: str
    full_name: str
    email: str
    contact: str | None = None
    status_membership: str


class OperatorListResponse(BaseModel):
    """Response envelope for the operator list endpoint."""

    success: bool
    message: str
    local: str
    data: list[OperatorItem] | None = None
    pagination: PageInfo | None = None
