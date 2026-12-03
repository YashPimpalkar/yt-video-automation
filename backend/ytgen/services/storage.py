"""Object storage for work files and finished videos: Neon Object Storage (S3 API) or a local folder."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Protocol

from ytgen.core.config import Settings


class Storage(Protocol):
    def put(self, key: str, path: Path) -> None: ...
    def get(self, key: str, path: Path) -> bool: ...
    def exists(self, key: str) -> bool: ...
    def presign(self, key: str, seconds: int = 3600) -> str: ...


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


class S3Storage:
    """Credentials, endpoint and region come from the AWS_* env vars Neon injects."""

    def __init__(self, bucket: str, endpoint: str | None) -> None:
        import boto3
        from boto3.s3.transfer import TransferConfig
        from botocore.config import Config

        self.bucket = bucket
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
        return str(
            self.s3.generate_presigned_url(
                "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=seconds
            )
        )


def make_storage(settings: Settings) -> Storage:
    if settings.aws_endpoint_url_s3:
        return S3Storage(settings.storage_bucket, settings.aws_endpoint_url_s3)
    return LocalStorage(settings.work_dir / "storage")
