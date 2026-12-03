# Authentication and authorization

**Identity:** Neon Managed Better Auth. The dashboard signs in with email + password and gets a short-lived JWT
(EdDSA) from `{NEON_AUTH_BASE_URL}/token`. The API verifies it against the JWKS (`app/auth/jwt.py`; only EdDSA,
issuer = auth origin, expiry checked). Passwords never reach our code.

**Authorization:** our `app_users` table (`id` = auth user id, email, role, permissions, disabled).
`app/deps.py::current_user` loads it; first sign-in auto-creates the row (`ADMIN_EMAIL` → admin, anyone else → user
with no permissions until an admin grants some). Every route uses `Depends(require("<permission>"))`.

| Permission | Allows |
|---|---|
| `topics.view` | list topics |
| `topics.suggest` | add a topic, ask the LLM for ideas |
| `topics.manage` | accept / reject topics |
| `script.generate` | generate a script |
| `script.edit` | edit a script before render |
| `video.render` | start render, retry |
| `video.upload` | request upload |
| `video.approve` | make a review-mode video public |
| `jobs.view_all` | see everyone's jobs (else own only) |
| `run.trigger` | start a pipeline tick |
| `users.manage` | create users, change role/permissions, disable |
| `settings.manage` | change dashboard settings |

Admin has all of them. Default user grant: `topics.view`, `topics.suggest`, `script.generate`, `video.upload`.

**Seeding:** `ytgen users seed` creates the admin (`ADMIN_EMAIL/ADMIN_PASSWORD`) and one user (`USER_EMAIL/USER_PASSWORD`)
in Neon Auth and `app_users`; idempotent. Admin creates more users from the Users page (`POST /api/users`).

**Realtime:** the ops function verifies the same JWT and seals a jobs query scoped to the user (or all, with
`jobs.view_all`). Tests: `tests/unit/test_jwt.py`, `test_permissions.py`, `tests/integration/test_api.py`.
