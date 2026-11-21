"""Pydantic schemas for the users module."""

from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.core.pagination import PageInfo


class EmailVerificationRequest(BaseModel):
    """Input payload for POST /users/email-verification."""

    email: EmailStr
    turnstile_code: str


class EmailVerificationResponse(BaseModel):
    """Standard response envelope for the email verification endpoint."""

    success: bool
    message: str
    local: str


class LoginRequest(BaseModel):
    """Input payload for POST /users/login."""

    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Standard response envelope for the login endpoint."""

    success: bool
    message: str
    local: str
    access_token: str | None = None


class ProfileData(BaseModel):
    """Profile of the logged-in user. Fields that do not apply to the role are null."""

    full_name: str
    email: str | None = None
    contact: str | None = None
    institution_name: str | None = None
    institution_description: str | None = None
    institution_status: str | None = None
    country_name: str | None = None
    admin_status: str | None = None
    # Fields the caller's role is allowed to change via PATCH /users/me.
    editable_fields: list[str]


class ProfileResponse(BaseModel):
    """Response envelope for GET/PATCH /users/me."""

    success: bool
    message: str
    local: str
    data: ProfileData | None = None


class SearchedUser(BaseModel):
    """One operator found by GET /users/search."""

    id: str
    name: str
    contact: str | None = None
    registered_at: datetime
    status_membership: str


class SearchUsersResponse(BaseModel):
    """Response envelope for the user search endpoint."""

    success: bool
    message: str
    local: str
    data: list[SearchedUser] | None = None
    pagination: PageInfo | None = None
