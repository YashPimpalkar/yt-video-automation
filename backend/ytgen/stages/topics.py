"""Topic ideas: suggest with the LLM, normalize, dedupe (set lookups, O(n)), pick the best."""

from __future__ import annotations

import re
from typing import Protocol

from ytgen.core.models import TopicIdea, TopicIdeas
from ytgen.prompts import topics_prompt

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


class _LLM(Protocol):
    def generate_json(self, prompt: str, schema: type[TopicIdeas]) -> TopicIdeas: ...


def normalize_title(title: str) -> str:
    return _NON_ALNUM.sub(" ", title.lower()).strip()


def dedupe(ideas: list[TopicIdea], existing: set[str]) -> list[TopicIdea]:
    seen = set(existing)
    kept: list[TopicIdea] = []
    for idea in ideas:
        key = normalize_title(idea.title)
        if key and key not in seen:
            seen.add(key)
            kept.append(idea)
    return kept


def pick_top(ideas: list[TopicIdea], n: int) -> list[TopicIdea]:
    return sorted(ideas, key=lambda i: -i.score)[:n]  # sorted() is stable: ties keep LLM order


def suggest(llm: _LLM, niche: str, count: int, existing: set[str], language: str = "en") -> list[TopicIdea]:
    return dedupe(llm.generate_json(topics_prompt(niche, count, language), TopicIdeas).ideas, existing)
