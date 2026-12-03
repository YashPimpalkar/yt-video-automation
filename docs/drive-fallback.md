# Google Drive fallback

`stages/upload.py::plan_upload` decides the targets: YouTube not configured, or YouTube upload failed / out of quota →
upload MP4 + thumbnail + `metadata.json` to Drive folder `YTGen/<date>-<slug>/` (scope `drive.file`), job `in_drive`
(and a YouTube retry stays queued after a quota hit). `DRIVE_BACKUP=always` copies every video to Drive as well.
Tests: `tests/unit/test_upload_plan.py`.
