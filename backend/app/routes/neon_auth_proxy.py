"""Same-origin proxy to Neon Auth for the dashboard (`/neon-auth/<auth path>/...`).

Why: some networks' DNS refuses *.neon.tech, so the browser can't reach Neon Auth directly. Vercel rewrites
can't do it either: they always add X-Forwarded-Host, and Neon Auth answers INVALID_HOSTNAME to that.
This route forwards only to the configured NEON_AUTH_BASE_URL host and path (no open proxy), drops
X-Forwarded-*/hop headers, and strips the cookie Domain so session cookies stay on the dashboard's host.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.deps import get_settings_dep
from ytgen.core.config import Settings

router = APIRouter(tags=["neon-auth-proxy"])

_DROP_REQUEST = {"host", "content-length", "connection", "accept-encoding", "forwarded", "x-real-ip"}
_DROP_RESPONSE = {"content-length", "content-encoding", "transfer-encoding", "connection", "set-cookie"}
_DOMAIN = re.compile(r";\s*domain=[^;]*", re.IGNORECASE)


def _upstream(settings: Settings, path: str) -> str:
    if not settings.neon_auth_base_url:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "NEON_AUTH_BASE_URL is not set")
    base = urlsplit(settings.neon_auth_base_url)
    prefix = base.path.strip("/")
    if path != prefix and not path.startswith(prefix + "/"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not found")
    return f"https://{base.netloc}/{path}"


def _request_headers(request: Request) -> dict[str, str]:
    return {
        k: v
        for k, v in request.headers.items()
        if k not in _DROP_REQUEST and not k.startswith("x-forwarded-") and not k.startswith("x-vercel-")
    }


@router.api_route(
    "/neon-auth/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    include_in_schema=False,
)
async def neon_auth(path: str, request: Request, settings: Settings = Depends(get_settings_dep)) -> Response:
    url = _upstream(settings, path)
    async with httpx.AsyncClient(timeout=30) as client:
        upstream = await client.request(
            request.method,
            url,
            params=str(request.query_params),
            headers=_request_headers(request),
            content=await request.body(),
        )
    response = Response(upstream.content, status_code=upstream.status_code)
    for k, v in upstream.headers.multi_items():
        if k.lower() not in _DROP_RESPONSE:
            response.headers.append(k, v)
    for cookie in upstream.headers.get_list("set-cookie"):
        response.headers.append("set-cookie", _DOMAIN.sub("", cookie))
    return response
