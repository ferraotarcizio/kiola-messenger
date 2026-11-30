"""Object storage client (MinIO, through the S3 protocol).

The code talks S3 only, so moving to another S3-compatible service (for example Oracle Object
Storage) changes only the endpoint and the keys in the environment.
"""

import logging
import os
import threading
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

DEFAULT_BUCKET = "kiola-messenger"

_bucket_lock = threading.Lock()
_bucket_ready = False


class StorageError(Exception):
    """The object storage could not complete the operation."""


def _bucket() -> str:
    return os.getenv("MINIO_BUCKET", DEFAULT_BUCKET)


@lru_cache(maxsize=1)
def _client():
    """One boto3 client per process (clients are thread-safe)."""
    endpoint = os.getenv("MINIO_ENDPOINT", "minio:9000")
    scheme = "https" if os.getenv("MINIO_USE_SSL", "").lower() in {"1", "true", "yes"} else "http"
    if "://" not in endpoint:
        endpoint = f"{scheme}://{endpoint}"
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
        region_name=os.getenv("MINIO_REGION", "us-east-1"),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 2},
        ),
    )


def ensure_bucket() -> None:
    """Create the private bucket when it is missing. Safe to call many times."""
    global _bucket_ready
    if _bucket_ready:
        return
    with _bucket_lock:
        if _bucket_ready:
            return
        client = _client()
        try:
            client.head_bucket(Bucket=_bucket())
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code not in {"404", "NoSuchBucket", "NotFound"}:
                raise StorageError(f"Storage is not reachable ({code or 'error'}).") from exc
            try:
                client.create_bucket(Bucket=_bucket())
                logger.info("Created the storage bucket %s.", _bucket())
            except ClientError as create_exc:
                raise StorageError("The storage bucket could not be created.") from create_exc
        except Exception as exc:
            raise StorageError("Storage is not reachable.") from exc
        _bucket_ready = True


def put_pdf(key: str, data: bytes) -> None:
    """Store one PDF under `key`."""
    try:
        ensure_bucket()
        _client().put_object(Bucket=_bucket(), Key=key, Body=data, ContentType="application/pdf")
    except StorageError:
        raise
    except Exception as exc:
        raise StorageError("The document could not be stored.") from exc


def get_object_bytes(key: str) -> bytes:
    """Read one object fully."""
    try:
        return _client().get_object(Bucket=_bucket(), Key=key)["Body"].read()
    except Exception as exc:
        raise StorageError("The stored document could not be read.") from exc


def delete_object(key: str) -> None:
    """Delete one object. A missing object is not an error (S3 delete is idempotent)."""
    try:
        _client().delete_object(Bucket=_bucket(), Key=key)
    except Exception as exc:
        raise StorageError("The stored document could not be deleted.") from exc
