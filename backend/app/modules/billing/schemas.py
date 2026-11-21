"""Pydantic schemas for the billing module."""

from pydantic import BaseModel

from app.modules.billing.enums import CountryStatus


class CountryResponse(BaseModel):
    """Response schema for a single country."""

    id: str
    name: str
    code: str
    currency_name: str
    currency_code: str
    status: CountryStatus


class CountryListResponse(BaseModel):
    """Standard response envelope for listing countries."""

    success: bool
    message: str
    local: str
    data: list[CountryResponse] | None = None


class CountryCreateRequest(BaseModel):
    """Request schema for creating a new country."""

    name: str
    code: str
    currency_name: str
    currency_code: str


class CountryDetailResponse(BaseModel):
    """Standard response envelope for a single country operation."""

    success: bool
    message: str
    local: str
    data: CountryResponse | None = None
