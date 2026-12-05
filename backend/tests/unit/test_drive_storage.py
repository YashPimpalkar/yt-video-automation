"""Work files and finished videos live in Google Drive (<root>/ytgen-work/jobs/<id>/), not the Neon bucket.
Files from before the switch are still read from the bucket (FallbackStorage)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from ytgen.core.config import Settings
from ytgen.services.drive_storage import DriveStorage
from ytgen.services.storage import FallbackStorage, LocalStorage, make_storage


@dataclass
class FakeDrive:
    """In-memory Drive: folders and files by (name, parent)."""

    folders: dict[tuple[str, str | None], str] = field(default_factory=dict)
    files: dict[tuple[str, str], tuple[str, bytes]] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)

    def folder(self, name: str, parent: str | None, create: bool = True) -> str | None:
        key = (name, parent)
        if key not in self.folders:
            if not create:
                return None
            self.folders[key] = f"f{len(self.folders)}"
            self.log.append(f"mkdir {name}")
        return self.folders[key]

    def find(self, name: str, parent: str) -> str | None:
        hit = self.files.get((name, parent))
        return hit[0] if hit else None

    def put_file(self, path: Path, name: str, parent: str, mime: str, file_id: str | None = None) -> str:
        fid = file_id or f"id{len(self.files)}"
        self.files[(name, parent)] = (fid, path.read_bytes())
        self.log.append(f"{'update' if file_id else 'create'} {name} {mime}")
        return fid

    def download(self, file_id: str, path: Path) -> None:
        path.write_bytes(next(data for fid, data in self.files.values() if fid == file_id))

    def quota(self) -> tuple[int, int | None]:
        return 1234, 15 * 1024**3


def make(tmp_path: Path) -> tuple[DriveStorage, FakeDrive, Path]:
    drive = FakeDrive()
    src = tmp_path / "final.mp4"
    src.write_bytes(b"mp4-v1")
    return DriveStorage(drive, root="ROOT"), drive, src


def test_put_creates_job_folders_once_and_updates_instead_of_duplicating(tmp_path: Path) -> None:
    store, drive, src = make(tmp_path)
    store.put("jobs/j1/final.mp4", src)
    src.write_bytes(b"mp4-v2")
    store.put("jobs/j1/final.mp4", src)
    store.put("jobs/j1/thumb.jpg", src)
    assert drive.log == [
        "mkdir ytgen-work",
        "mkdir jobs",
        "mkdir j1",
        "create final.mp4 video/mp4",
        "update final.mp4 video/mp4",
        "create thumb.jpg image/jpeg",
    ]
    assert ("ytgen-work", "ROOT") in drive.folders


def test_get_exists_and_link(tmp_path: Path) -> None:
    store, _, src = make(tmp_path)
    out = tmp_path / "back.mp4"
    assert not store.exists("jobs/j1/final.mp4")
    assert store.get("jobs/j1/final.mp4", out) is False
    store.put("jobs/j1/final.mp4", src)
    assert store.exists("jobs/j1/final.mp4")
    assert store.get("jobs/j1/final.mp4", out) and out.read_bytes() == b"mp4-v1"
    # Private link: plays for the signed-in Google account; nothing is shared publicly.
    assert store.presign("jobs/j1/final.mp4") == "https://drive.google.com/file/d/id0/view"
    with pytest.raises(FileNotFoundError):
        store.presign("jobs/j2/final.mp4")


def test_usage_and_limit_come_from_the_drive_account(tmp_path: Path) -> None:
    store, _, _ = make(tmp_path)
    assert store.usage_bytes() == 1234 and store.limit_bytes() == 15 * 1024**3


def test_fallback_reads_old_bucket_files_but_writes_only_to_drive(tmp_path: Path) -> None:
    new, old = LocalStorage(tmp_path / "drive"), LocalStorage(tmp_path / "bucket")
    src = tmp_path / "a.wav"
    src.write_bytes(b"old")
    old.put("jobs/j1/voice_0.wav", src)
    store = FallbackStorage(new, old)
    out = tmp_path / "out.wav"
    assert store.exists("jobs/j1/voice_0.wav") and store.get("jobs/j1/voice_0.wav", out)
    assert store.presign("jobs/j1/voice_0.wav") == old.presign("jobs/j1/voice_0.wav")
    store.put("jobs/j1/voice_1.wav", src)
    assert new.exists("jobs/j1/voice_1.wav") and not old.exists("jobs/j1/voice_1.wav")
    assert store.presign("jobs/j1/voice_1.wav") == new.presign("jobs/j1/voice_1.wav")


def _settings(storage: str) -> Settings:
    client = json.dumps({"installed": {"client_id": "id", "client_secret": "secret"}})
    token = json.dumps({"refresh_token": "r", "scopes": ["https://www.googleapis.com/auth/drive"]})
    return Settings(
        database_url="sqlite://",
        yt_client_secret_json=client,
        yt_token_json=token,
        drive_folder_id="FOLDER123",
        storage=storage,
    )


def test_make_storage_uses_drive_when_configured() -> None:
    store = make_storage(_settings("drive"))
    assert isinstance(store, FallbackStorage) and isinstance(store.primary, DriveStorage)
    assert isinstance(make_storage(_settings("bucket")), LocalStorage)
    # Without a Google token Drive isn't configured: the bucket (here the local folder) stays in use.
    assert isinstance(make_storage(Settings(database_url="sqlite://")), LocalStorage)
