"""Live end-to-end check against the real Neon branch (run inside the dev container).

Signs in through Neon Auth, calls the API with the JWT, checks permissions, the Realtime seal function,
object storage and the AI Gateway. Never prints secrets.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import httpx

API = os.environ.get("E2E_API", "http://api:8000")
AUTH = os.environ["NEON_AUTH_BASE_URL"].rstrip("/")
ORIGIN = "http://localhost:5173"
OPS = f"https://{os.environ['NEON_BRANCH_ID']}-ops{os.environ['NEON_FUNCTION_HOST_SUFFIX']}"
results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


# Cold starts (API JWKS fetch, Neon compute wake-up) can take longer than httpx's 5 s default.
http = httpx.Client(timeout=60)


def token_for(email: str, password: str) -> str:
    with httpx.Client(headers={"Origin": ORIGIN}, timeout=20) as c:
        r = c.post(f"{AUTH}/sign-in/email", json={"email": email, "password": password})
        r.raise_for_status()
        t = c.get(f"{AUTH}/token")
        t.raise_for_status()
        return str(t.json()["token"])


def main() -> int:
    admin = token_for(os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])
    user = token_for(os.environ["USER_EMAIL"], os.environ["USER_PASSWORD"])
    record("neon auth sign-in + JWT (admin, user)", bool(admin and user))
    h = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731

    me = http.get(f"{API}/api/me", headers=h(admin)).json()
    record(
        "API verifies JWT; admin email is admin",
        me.get("role") == "admin",
        f"perms={len(me.get('permissions', []))}",
    )
    um = http.get(f"{API}/api/me", headers=h(user)).json()
    record(
        "seeded user has default permissions",
        "script.generate" in um.get("permissions", []),
        str(um.get("permissions")),
    )
    record(
        "forged token rejected", http.get(f"{API}/api/me", headers=h(admin[:-4] + "AAAA")).status_code == 401
    )
    record("user blocked from users.manage", http.get(f"{API}/api/users", headers=h(user)).status_code == 403)
    users = http.get(f"{API}/api/users", headers=h(admin)).json()
    record("admin lists users from Postgres", len(users) >= 2, f"{len(users)} users")

    r = http.post(
        f"{API}/api/topics",
        json={"title": "Why the Moon is drifting away", "formats": ["short"]},
        headers=h(user),
    )
    record("DB write via API (topic add)", r.status_code in (201, 409), str(r.status_code))
    t = http.get(f"{API}/api/topics", headers=h(user))
    record("DB read via API (topics)", t.status_code == 200 and len(t.json()) >= 1)

    live = http.post(f"{OPS}/live/jobs", headers=h(user) | {"Origin": ORIGIN}, timeout=30)
    record(
        "realtime: ops function seals live jobs query",
        live.status_code == 200,
        f"keys={list(live.json())[:4]}",
    )
    record(
        "realtime: ops function rejects no token",
        http.post(f"{OPS}/live/jobs", timeout=30).status_code == 401,
    )
    record("functions: ops health", http.get(OPS, timeout=30).json().get("ok") is True)

    from ytgen.core.config import Settings
    from ytgen.services.storage import make_storage

    store = make_storage(Settings(storage_public_base=None))  # direct link: no browser rewrite here
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "a.txt", Path(tmp) / "b.txt"
        src.write_text("hello storage")
        store.put("e2e/probe.txt", src)
        ok = store.get("e2e/probe.txt", dst) and dst.read_text() == "hello storage"
        url = store.presign("e2e/probe.txt", 60)
        fetched = http.get(url).text == "hello storage"
    record("object storage put/get/presigned download", bool(ok and fetched))

    sc = http.post(
        f"{API}/api/scripts",
        json={"topic": "Why the Moon is drifting away", "format": "short"},
        headers=h(user),
        timeout=240,
    )
    body = sc.json()
    record(
        "LLM script via API (falls back if a model is down)",
        sc.status_code == 201 and len(body.get("script", {}).get("scenes", [])) >= 3,
        f"HTTP {sc.status_code} pinned={body.get('pinned')}" if sc.status_code == 201 else sc.text[:160],
    )

    gw = http.post(
        f"{os.environ['NEON_AI_GATEWAY_BASE_URL'].rstrip('/')}/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['NEON_AI_GATEWAY_TOKEN']}"},
        json={"model": "databricks-gpt-oss-20b", "messages": [{"role": "user", "content": "hi"}]},
        timeout=30,
    )
    record(
        "ai gateway reachable (needs prepaid credits)",
        gw.status_code in (200, 403),
        f"HTTP {gw.status_code}: {gw.text[:120]}",
    )
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
