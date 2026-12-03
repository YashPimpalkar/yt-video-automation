"""Prompt templates. Edit the .md files; these helpers only fill them in."""

from __future__ import annotations

from importlib import resources

from ytgen.core.models import FORMAT_SPECS


def _template(name: str) -> str:
    return resources.files(__name__).joinpath(name).read_text(encoding="utf-8")


def script_prompt(topic: str, fmt: str, language: str) -> str:
    spec = FORMAT_SPECS[fmt]
    return _template(f"script_{fmt}.md").format(
        topic=topic,
        language=language,
        seconds=spec.target_seconds,
        min_scenes=spec.min_scenes,
        max_scenes=spec.max_scenes,
        words=int(spec.target_seconds * 2.5),
    )


def topics_prompt(niche: str, count: int, language: str) -> str:
    return _template("topics.md").format(niche=niche or "general interest", count=count, language=language)
