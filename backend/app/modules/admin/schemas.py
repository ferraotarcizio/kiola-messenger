"""Pydantic schemas for the admin module."""

from pydantic import BaseModel

from app.core.pagination import PageInfo
from app.modules.institutions.enums import InstitutionStatus, InstitutionType


class InstitutionResponse(BaseModel):
    """Response schema for a single institution."""

    id: str
    name: str
    type: InstitutionType
    country_name: str
    description: str | None
    status: InstitutionStatus


class InstitutionListResponse(BaseModel):
    """Standard response envelope for listing institutions."""

    success: bool
    message: str
    local: str
    data: list[InstitutionResponse] | None = None
    pagination: PageInfo | None = None


class InstitutionDetailResponse(BaseModel):
    """Standard response envelope for a single institution operation."""

    success: bool
    message: str
    local: str
    data: InstitutionResponse | None = None
