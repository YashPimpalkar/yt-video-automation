# Quota auto-resume and one model per video

- Quota keys are `provider:model` (`services/pinning.py::quota_key`), so one model running out doesn't block another.
- First use of a role on a job pins the first configured, unblocked model (`choose`). If that model fails **before
  producing anything**, the next is tried (`first_success`). After that the pin never changes.
- `QuotaExhausted` on a pinned model → the key is blocked in `quota_blocks` until `next_reset` (`services/quota.py`:
  `Retry-After` if given; Gemini/YouTube/Drive at midnight Pacific; others +1 h) and the job goes `waiting_quota` with
  `resume_at`, keeping its stage.
- Every tick (`services/scheduler.py`) runs due jobs first. While Gemini is blocked, new videos pin Groq; paused
  videos keep waiting for Gemini.
- Tests: `tests/unit/test_pinning.py`, `test_quota.py`, `tests/integration/test_pipeline.py`.
