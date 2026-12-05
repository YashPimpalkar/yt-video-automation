"""Storage for work files and finished videos: Google Drive (default, `services/drive_storage.py`), Neon
Object Storage (S3 API) or a local folder. With Drive, files saved to the bucket before the switch are
still read."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit

from ytgen.core.config import Settings


class Storage(Protocol):
    def put(self, key: str, path: Path) -> None: ...
    def get(self, key: str, path: Path) -> bool: ...
    def exists(self, key: str) -> bool: ...
    def presign(self, key: str, seconds: int = 3600) -> str: ...
    def usage_bytes(self) -> int: ...
    def limit_bytes(self) -> int | None: ...


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def put(self, key: str, path: Path) -> None:
        dst = self.root / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst)

    def get(self, key: str, path: Path) -> bool:
        src = self.root / key
        if not src.exists():
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)
        return True

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def presign(self, key: str, seconds: int = 3600) -> str:
        return (self.root / key).resolve().as_uri()

    def usage_bytes(self) -> int:
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())

    def limit_bytes(self) -> int | None:
        return None


_MIME = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".wav": "audio/wav", ".json": "application/json"}


class S3Storage:
    """Credentials, endpoint and region come from the AWS_* env vars Neon injects."""

    def __init__(self, bucket: str, endpoint: str | None, public_base: str | None = None) -> None:
        import boto3
        from boto3.s3.transfer import TransferConfig
        from botocore.config import Config

        self.bucket = bucket
        # e.g. "/neon-storage": links become same-origin for browsers that can't resolve *.neon.tech
        self.public_base = public_base.rstrip("/") if public_base else None
        # Fewer, smaller parallel parts: a 143 MB clip over 10 parallel connections got dropped.
        self.transfer = TransferConfig(multipart_chunksize=16 * 1024 * 1024, max_concurrency=4)
        self.s3: Any = boto3.client(
            "s3",
            endpoint_url=endpoint,
            config=Config(
                s3={"addressing_style": "path"},
                signature_version="s3v4",
                retries={"max_attempts": 6, "mode": "standard"},  # retries dropped connections and 5xx
            ),
        )

    def put(self, key: str, path: Path) -> None:
        self.s3.upload_file(str(path), self.bucket, key, Config=self.transfer)  # multipart, streamed

    def get(self, key: str, path: Path) -> bool:
        if not self.exists(key):
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        self.s3.download_file(self.bucket, key, str(path))
        return True

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
        except ClientError:
            return False
        return True

    def presign(self, key: str, seconds: int = 3600) -> str:
        params = {"Bucket": self.bucket, "Key": key}
        if mime := _MIME.get(Path(key).suffix):
            params["ResponseContentType"] = (
                mime  # play/show inline instead of downloading binary/octet-stream
            )
        url = str(self.s3.generate_presigned_url("get_object", Params=params, ExpiresIn=seconds))
        if not self.public_base:
            return url
        parts = urlsplit(url)
        return f"{self.public_base}{parts.path}?{parts.query}"

    def usage_bytes(self) -> int:
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket)
        return sum(o["Size"] for page in pages for o in page.get("Contents", []))

    def limit_bytes(self) -> int | None:
        return None  # Neon doesn't publish one; STORAGE_LIMIT_GB can set it


class FallbackStorage:
    """Writes to `primary`; reads fall back to `legacy` (files saved before switching storage)."""

    def __init__(self, primary: Storage, legacy: Storage) -> None:
        self.primary = primary
        self.legacy = legacy

    def put(self, key: str, path: Path) -> None:
        self.primary.put(key, path)

    def get(self, key: str, path: Path) -> bool:
        return self.primary.get(key, path) or self.legacy.get(key, path)

    def exists(self, key: str) -> bool:
        return self.primary.exists(key) or self.legacy.exists(key)

    def presign(self, key: str, seconds: int = 3600) -> str:
        store = self.primary if self.primary.exists(key) else self.legacy
        return store.presign(key, seconds)

    def usage_bytes(self) -> int:
        return self.primary.usage_bytes()

    def limit_bytes(self) -> int | None:
        return self.primary.limit_bytes()


def _bucket(settings: Settings) -> Storage:
    if settings.aws_endpoint_url_s3:
        return S3Storage(settings.storage_bucket, settings.aws_endpoint_url_s3, settings.storage_public_base)
    return LocalStorage(settings.work_dir / "storage")


def make_storage(settings: Settings) -> Storage:
    """STORAGE=drive (default) uses Google Drive when it's configured, else the bucket."""
    from ytgen.providers.upload.drive import Drive, drive_configured

    if settings.storage == "drive" and drive_configured(settings):
        from ytgen.services.drive_storage import DriveStorage

        drive = Drive(settings)
        return FallbackStorage(DriveStorage(drive, drive.root()), _bucket(settings))
    return _bucket(settings)
