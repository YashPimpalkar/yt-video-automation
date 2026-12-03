from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routes import admin, jobs, me, neon_auth_proxy, topics, users
from ytgen.core.config import get_settings
from ytgen.core.errors import NotConfigured, ProviderError


def create_app() -> FastAPI:
    app = FastAPI(title="yt-video-automation API", version="0.1.0")
    origins = [o.strip() for o in get_settings().cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    for module in (me, users, topics, jobs, admin, neon_auth_proxy):
        app.include_router(module.router)

    @app.exception_handler(ProviderError)
    async def provider_error(_: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=502)

    @app.exception_handler(NotConfigured)
    async def not_configured(_: Request, exc: NotConfigured) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=503)

    return app


app = create_app()
