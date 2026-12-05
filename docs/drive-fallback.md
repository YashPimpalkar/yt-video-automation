# Google Drive fallback

`stages/upload.py::plan_upload` decides the targets: YouTube not configured, or YouTube upload failed / out of quota →
upload MP4 + thumbnail + `metadata.json` to Drive folder `<root>/<date>-<slug>/`, job `in_drive`
(and a YouTube retry stays queued after a quota hit). `DRIVE_BACKUP=always` (default) copies every video to Drive
**first**, then uploads to YouTube, so a safe copy exists before YouTube is tried; `fallback` uses Drive only when
YouTube fails.
Root folder: `DRIVE_FOLDER_ID` (your own folder; a share link works too, the ID is taken from it). Google's narrow
`drive.file` scope can't write into a folder the app didn't create, so with `DRIVE_FOLDER_ID` set `ytgen auth` asks
for the full `drive` scope (`google_oauth.scopes_for`), and Drive only counts as configured when the token has it.
Without `DRIVE_FOLDER_ID` the app makes and uses its own `YTGen/` folder with `drive.file`.
Tests: `tests/unit/test_upload_plan.py`, `tests/integration/test_drive_folder.py`.
