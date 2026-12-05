"""Typed settings from env vars. Every new setting goes here and in .env.example, nowhere else."""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Folder with alembic.ini and assets/ (set YTGEN_HOME when the package is installed elsewhere, e.g. Docker).
BACKEND_DIR = Path(os.environ.get("YTGEN_HOME") or Path(__file__).resolve().parents[2])
REPO_DIR = BACKEND_DIR.parent


class ProviderRef(BaseModel):
    """One entry of a provider priority list: `provider[:model[:voice]]`."""

    provider: str
    model: str = ""
    voice: str | None = None


def parse_provider_list(raw: str) -> list[ProviderRef]:
    refs: list[ProviderRef] = []
    for item in (part.strip() for part in raw.split(",")):
        if not item:
            continue
        provider, _, rest = item.partition(":")
        # Model ids may contain "/" but not ":"; the optional third part is the voice.
        model, _, voice = rest.partition(":")
        refs.append(ProviderRef(provider=provider, model=model, voice=voice or None))
    return refs


def _split(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


def _env_files() -> tuple[str, ...]:
    raw = os.environ.get("YTGEN_ENV_FILES")
    if raw is not None:
        return tuple(p for p in raw.split(",") if p)
    return (str(REPO_DIR / ".env.local"), str(REPO_DIR / ".env"), str(BACKEND_DIR / ".env"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", env_file_encoding="utf-8")

    # Storage
    database_url: str = "sqlite:///./ytgen.db"
    database_url_unpooled: str | None = None
    storage_bucket: str = "videos"
    storage_public_base: str | None = None  # "/neon-storage" on Vercel: same-origin preview links
    aws_endpoint_url_s3: str | None = None
    work_dir: Path = Path("work")

    # Provider keys (all free tiers)
    gemini_api_key: str | None = None
    groq_api_key: str | None = None
    nvidia_api_key: str | None = None  # build.nvidia.com free endpoints (nvapi-...)
    cloudflare_account_id: str | None = None  # Workers AI images (free daily allowance)
    cloudflare_api_token: str | None = None
    pexels_api_key: str | None = None
    pixabay_api_key: str | None = None
    yt_client_secret_json: str | None = None
    yt_token_json: str | None = None
    # Drive copies go into this folder (ID or share link; needs scope `drive`). Unset: app-made "YTGen".
    drive_folder_id: str | None = None

    # Provider priority lists (first available wins, then pinned per video)
    llm_providers: str = (
        "gemini:gemini-3.5-flash,groq:openai/gpt-oss-120b,"
        "nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b,nvidia:nvidia/nemotron-3.5-lightning-30b-a3b"
    )
    # No Groq Orpheus: Canopy Labs terms are personal/non-commercial use (see AGENTS.md rule 10).
    # AI image for scenes with no matching stock clip (provider:model); "" turns it off.
    # Tried in order; a failing service is skipped for the run; if all fail the scene gets a stock clip.
    image_provider: str = (
        "cloudflare:@cf/black-forest-labs/flux-1-schnell,nvidia:black-forest-labs/flux.1-schnell"
    )
    # Story scenes drawn from reference pictures of the setting and cast (same faces every scene); "" = off.
    ref_image_provider: str = "cloudflare:@cf/black-forest-labs/flux-2-klein-4b"
    kokoro_dir: Path = Path("/opt/kokoro")  # Kokoro-82M model + voices (baked into the Docker image)
    # Kokoro first: no API quota. Gemini voices can be added back, e.g.
    # "gemini:gemini-3.8-flash-tts:Kore,kokoro:kokoro-82m:af_heart,piper".
    tts_providers: str = "kokoro:kokoro-82m:af_heart,piper"
    captions_providers: str = "groq:whisper-large-v3-turbo,local:base"
    footage_provider: str = "pixabay"  # pixabay | pexels | veo
    veo_model: str | None = None  # e.g. veo-3.1-generate-preview; paid, off by default
    upload_targets: str = "youtube,drive"

    # Behaviour
    formats: str = "short,long"
    publish_mode: Literal["review", "auto"] = "review"
    require_upload_request: bool = False
    drive_backup: Literal["fallback", "always"] = "always"
    # Object storage limit of your Neon plan, for the dashboard's Quotas bar; 0 = unknown (size only).
    storage_limit_gb: float = 0.0
    # Where work files and videos are kept: "drive" (Google Drive, when configured) or "bucket" (Neon).
    storage: Literal["drive", "bucket"] = "drive"
    videos_per_day: int = Field(default=2, ge=0, le=20)
    niche: str = ""
    language: str = "en"
    synthetic_media: bool = False
    music_volume: float = 0.12
    download_concurrency: int = Field(default=4, ge=1, le=16)
    tick_budget_minutes: int = 300

    # Auth + dashboard
    neon_auth_base_url: str | None = None
    neon_auth_jwks_url: str | None = None
    admin_email: str | None = None
    cors_origins: str = "http://localhost:5173"

    # Dispatch of pipeline runs
    dispatch_mode: Literal["github", "local", "none"] = "none"
    github_repo: str | None = None
    github_dispatch_token: str | None = None
    github_workflow: str = "pipeline.yml"

    @field_validator("drive_folder_id")
    @classmethod
    def _folder_id(cls, v: str | None) -> str | None:
        """Accept a Drive share link (…/folders/<id>?usp=sharing) or a bare ID."""
        if not v or not v.strip():
            return None
        m = re.search(r"/folders/([A-Za-z0-9_-]+)", v)
        return m.group(1) if m else v.strip()

    @property
    def llm_refs(self) -> list[ProviderRef]:
        return parse_provider_list(self.llm_providers)

    @property
    def tts_refs(self) -> list[ProviderRef]:
        return parse_provider_list(self.tts_providers)

    @property
    def captions_refs(self) -> list[ProviderRef]:
        return parse_provider_list(self.captions_providers)

    @property
    def format_list(self) -> list[str]:
        return _split(self.formats)

    @property
    def upload_target_list(self) -> list[str]:
        return _split(self.upload_targets)

    @property
    def migrations_url(self) -> str:
        return self.database_url_unpooled or self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings(_env_file=_env_files())
