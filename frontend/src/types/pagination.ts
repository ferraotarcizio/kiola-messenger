/** Pagination metadata returned by the backend list endpoints (see `app/core/pagination.py`). */
export interface Pagination {
  page: number;
  page_size: number;
  has_next: boolean;
  has_previous: boolean;
}
