from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session, sessionmaker

# Tests never read real env files or keys.
os.environ["YTGEN_ENV_FILES"] = ""
for _key in (
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "NVIDIA_API_KEY",
    "PEXELS_API_KEY",
    "PIXABAY_API_KEY",
    "YT_TOKEN_JSON",
    "DATABASE_URL",
):
    os.environ.pop(_key, None)

from ytgen.core.config import Settings  # noqa: E402
from ytgen.db.engine import create_all, make_engine  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rate-limit waits (providers/http.py) never slow tests down; tests that check waits patch it again."""
    monkeypatch.setattr("ytgen.providers.http.time.sleep", lambda _s: None)


GEMINI_TTS = (
    "gemini:gemini-3.8-flash-tts:Kore,gemini:gemini-3.8-flash-lite-tts:Kore,"
    "gemini:gemini-3.1-flash-tts-preview:Kore,gemini:gemini-2.5-flash-preview-tts:Kore,"
    "kokoro:kokoro-82m:af_heart,piper"
)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        work_dir=tmp_path / "work",
        gemini_api_key="test-gemini",
        groq_api_key="test-groq",
        pexels_api_key="test-pexels",
        # The default voice is Kokoro only; pipeline tests use fake Gemini voices to exercise quota handling.
        tts_providers=GEMINI_TTS,
    )


@pytest.fixture
def session_factory(settings: Settings) -> sessionmaker[Session]:
    engine = make_engine(settings.database_url)
    create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as s:
        yield s
