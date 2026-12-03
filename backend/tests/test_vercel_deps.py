"""Vercel installs the API from pyproject.toml's core dependencies (not requirements.txt, not extras)."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _names(reqs: list[str]) -> set[str]:
    return {r.split(">")[0].split("=")[0].split("[")[0].strip().lower() for r in reqs}


def test_core_dependencies_cover_the_api() -> None:
    core = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    assert {"fastapi", "pyjwt", "boto3"} <= _names(core)


def test_requirements_txt_matches_core_dependencies() -> None:
    core = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["dependencies"]
    lines = (ROOT / "requirements.txt").read_text().splitlines()
    reqs = [ln for ln in lines if ln.strip() and not ln.startswith("#")]
    assert _names(reqs) == _names(core)


def test_backend_vercel_json_does_not_rewrite_paths() -> None:
    """The FastAPI preset routes by itself; a catch-all rewrite sent every request in as /api/index."""
    import json

    cfg = json.loads((ROOT / "vercel.json").read_text())
    assert not cfg.get("rewrites")
