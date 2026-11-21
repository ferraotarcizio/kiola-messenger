"""Reusable page-based pagination for list endpoints.

The window fetches `page_size + 1` rows: the extra row only tells whether a next page
exists, so no COUNT query is needed.
"""

from dataclasses import dataclass
from typing import TypeVar

from fastapi import Query
from pydantic import BaseModel

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

T = TypeVar("T")


@dataclass(frozen=True)
class PaginationParams:
    """Validated `page` (1-based) and `page_size` query parameters."""

    page: int = 1
    page_size: int = DEFAULT_PAGE_SIZE


class PageInfo(BaseModel):
    """Pagination metadata returned in the response envelope."""

    page: int
    page_size: int
    has_next: bool
    has_previous: bool


def pagination_params(
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
) -> PaginationParams:
    """FastAPI dependency: `?page=1&page_size=20`."""
    return PaginationParams(page=page, page_size=page_size)


def get_window(params: PaginationParams) -> tuple[int, int]:
    """Return `(limit, offset)` for the query. `limit` is `page_size + 1` (look-ahead row)."""
    return params.page_size + 1, (params.page - 1) * params.page_size


def build_page(rows: list[T], params: PaginationParams) -> tuple[list[T], PageInfo]:
    """Trim the look-ahead row and build the PageInfo for the fetched rows."""
    has_next = len(rows) > params.page_size
    return rows[: params.page_size], PageInfo(
        page=params.page,
        page_size=params.page_size,
        has_next=has_next,
        has_previous=params.page > 1,
    )
