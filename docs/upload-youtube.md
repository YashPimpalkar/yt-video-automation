# YouTube upload

`upload/youtube.py`: resumable upload with title/description/tags from the script, thumbnail, `selfDeclaredMadeForKids`
false, synthetic flag from `SYNTHETIC_MEDIA`. `PUBLISH_MODE=review` uploads private → job `awaiting_approval` →
`POST /api/jobs/{id}/approve` (permission `video.approve`) sets it public. `auto` uploads public → `published`.
`POST /api/jobs/{id}/reject` deletes the private upload and marks the job `rejected` (dashboard asks first).
**Upload unlisted** (`POST /api/jobs/{id}/unlisted`): uploads as Unlisted instead of Private (YouTube has no API drafts); the job then waits for Approve/Reject like a private upload.
`REQUIRE_UPLOAD_REQUEST=true` stops at `rendered` until someone with `video.upload` clicks Upload. Quota: YouTube's
10 000 units/day ≈ 6 uploads; a quota hit pauses until midnight Pacific. Setup in [setup.md](setup.md).
