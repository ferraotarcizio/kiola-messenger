"""Python enums for the rag_infra module.

Stored as VARCHAR in the database (native_enum=False). SQLAlchemy persists the member
NAME (e.g. 'READY'), so raw SQL conditions must use upper case.
"""

import enum


class DocumentStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class ChunkRole(str, enum.Enum):
    """What a chunk is in its document. A role only tags and lowers: it never removes text."""

    MAIN = "main"
    TOC = "toc"
    REFERENCES = "references"
