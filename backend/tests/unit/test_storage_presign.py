"""Preview links: browsers whose DNS refuses *.neon.tech can't open the storage host, so with
STORAGE_PUBLIC_BASE the link is same-origin (`/neon-storage/...`, rewritten to storage by
frontend/vercel.json). The signature only covers `host`, which the rewrite sets back, so it stays valid."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import pytest

from ytgen.core.config import Settings
from ytgen.services.storage import S3Storage, make_storage

ENDPOINT = "https://br-x.storage.example.neon.tech"


@pytest.fixture(autouse=True)
def aws_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("AWS_REGION", "us-east-2")


def test_presign_is_direct_by_default_and_plays_mp4_inline() -> None:
    url = S3Storage("videos", ENDPOINT).presign("jobs/j1/final.mp4")
    parts = urlsplit(url)
    assert f"{parts.scheme}://{parts.netloc}" == ENDPOINT
    assert parse_qs(parts.query)["response-content-type"] == ["video/mp4"]


def test_presign_uses_the_public_base_when_set() -> None:
    url = S3Storage("videos", ENDPOINT, public_base="/neon-storage/").presign("jobs/j1/final.mp4")
    assert url.startswith("/neon-storage/videos/jobs/j1/final.mp4?")
    assert "X-Amz-Signature=" in url


def test_make_storage_passes_the_setting() -> None:
    s = Settings(database_url="sqlite://", aws_endpoint_url_s3=ENDPOINT, storage_public_base="/neon-storage")
    assert make_storage(s).presign("jobs/j1/thumb.jpg").startswith("/neon-storage/")


def test_s3_usage_sums_every_page_of_objects() -> None:
    from botocore.stub import Stubber

    storage = S3Storage("videos", ENDPOINT)
    with Stubber(storage.s3) as stub:
        stub.add_response(
            "list_objects_v2",
            {"Contents": [{"Key": "a", "Size": 100}], "IsTruncated": True, "NextContinuationToken": "t"},
            {"Bucket": "videos"},
        )
        stub.add_response(
            "list_objects_v2",
            {"Contents": [{"Key": "b", "Size": 23}], "IsTruncated": False},
            {"Bucket": "videos", "ContinuationToken": "t"},
        )
        assert storage.usage_bytes() == 123
