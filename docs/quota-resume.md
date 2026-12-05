# Quota auto-resume and one model per video

- Quota keys are `provider:model` (`services/pinning.py::quota_key`), so one model running out doesn't block another.
- First use of a role on a job pins the first configured, unblocked model (`choose`). If that model fails **before
  producing anything**, the next is tried (`first_success`). After that the pin never changes.
- How long to wait comes from the API: a `Retry-After` header, else Google's `google.rpc.RetryInfo.retryDelay` in the
  error body (`providers/http.py`). Gemini's free tier has per-minute and per-day limits on the same 429; the
  `retryDelay` tells them apart (≈ 40 s vs. hours until midnight Pacific).
- **Short waits (≤ 90 s) are waited out in place** by `with_retries` on the same model — no pause, no block. TTS is
  sequential per scene, so a 10-requests-per-minute voice just slows the run down.
- `QuotaExhausted` on a pinned model with a longer (or unknown) wait → the key is blocked in `quota_blocks` until `next_reset` (`services/quota.py`:
  `Retry-After` if given; Gemini/YouTube/Drive at midnight Pacific; others +1 h) and the job goes `waiting_quota` with
  `resume_at`, keeping its stage.
- Every tick (`services/scheduler.py`) runs due jobs first. While Gemini is blocked, new videos pin Groq; paused
  videos keep waiting for Gemini.
- Tests: `tests/unit/test_pinning.py`, `test_quota.py`, `tests/integration/test_pipeline.py`.

Tick order: render jobs (queued, running, resumable) first, then `upload_queued` jobs, each oldest first, so a slow or
failing upload never holds up new videos.
Uploads run in their own thread during a tick, in parallel with renders, so neither waits for the other.

**Long voice quotas re-voice.** If the pinned TTS model resets in more than 1 h, the job drops its partial voice and
re-voices every scene with the next free model (one voice per video). Shorter waits pause on the same model.

## Quotas panel (dashboard Overview)

`GET /api/quotas` (`services/quotas.py::summary`) shows what the app knows; free APIs don't say how much is left:

- **Blocked now**: `quota_blocks` rows whose reset time is still ahead, soonest first.
- **YouTube**: uploads since midnight Pacific (YouTube's quota day) out of 6 (10,000 units ÷ 1,600 per upload).
  Counted from jobs with a `youtube_id` updated today, so an Approve on an older upload can count it again.
- **Storage**: bytes in the bucket (`Storage.usage_bytes`, lists every object), with a bar when `STORAGE_LIMIT_GB`
  is set. Size "unknown" means listing the bucket failed. The dashboard refreshes this every 5 min.

