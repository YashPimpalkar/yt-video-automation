"""Work files and finished videos in Google Drive instead of the Neon bucket.

A key like `jobs/<id>/clip_3.mp4` is the file `clip_3.mp4` in the folder `<root>/ytgen-work/jobs/<id>/`
(root = DRIVE_FOLDER_ID or the app's `YTGen` folder). Links are private Drive links: they open for the
signed-in owner, nothing is shared. The HTTP calls live in `providers/upload/drive.py`.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Protocol

WORK = "ytgen-work"
_MIME = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".wav": "audio/wav", ".json": "application/json"}


class DriveFiles(Protocol):
    def folder(self, name: str, parent: str | None, create: bool = True) -> str | None: ...
    def find(self, name: str, parent: str) -> str | None: ...
    def put_file(self, path: Path, name: str, parent: str, mime: str, file_id: str | None = None) -> str: ...
    def download(self, file_id: str, path: Path) -> None: ...
    def quota(self) -> tuple[int, int | None]: ...


class DriveStorage:
    def __init__(self, drive: DriveFiles, root: str) -> None:
        self.drive = drive
        self.root = root
        self._folders: dict[str, str] = {}  # folder path -> id, so each folder is looked up once
        self._lock = threading.Lock()  # voice/footage save from worker threads

    def _dir(self, key: str, create: bool) -> tuple[str | None, str]:
        path, _, name = key.rpartition("/")
        parts = [WORK, *filter(None, path.split("/"))]
        with self._lock:
            parent: str | None = self.root
            for depth in range(len(parts)):
                sub = "/".join(parts[: depth + 1])
                if sub not in self._folders:
                    found = self.drive.folder(parts[depth], parent, create=create)
                    if found is None:
                        return None, name
                    self._folders[sub] = found
                parent = self._folders[sub]
        return parent, name

    def _file(self, key: str) -> str | None:
        folder, name = self._dir(key, create=False)
        return self.drive.find(name, folder) if folder else None

    def put(self, key: str, path: Path) -> None:
        folder, name = self._dir(key, create=True)
        assert folder is not None
        mime = _MIME.get(Path(name).suffix.lower(), "application/octet-stream")
        self.drive.put_file(path, name, folder, mime, self.drive.find(name, folder))

    def get(self, key: str, path: Path) -> bool:
        file_id = self._file(key)
        if file_id is None:
            return False
        self.drive.download(file_id, path)
        return True

    def exists(self, key: str) -> bool:
        return self._file(key) is not None

    def presign(self, key: str, seconds: int = 3600) -> str:
        file_id = self._file(key)
        if file_id is None:
            raise FileNotFoundError(key)
        return f"https://drive.google.com/file/d/{file_id}/view"

    def usage_bytes(self) -> int:
        return self.drive.quota()[0]

    def limit_bytes(self) -> int | None:
        return self.drive.quota()[1]
