"""The API's LLM pool builds the model the pin names, so two models of one provider (e.g. two NVIDIA
models) are really two fallbacks, not the same model twice."""

from __future__ import annotations

from app.deps import get_llm_pool
from ytgen.core.config import Settings
from ytgen.core.models import Pin


def test_pool_builds_the_pinned_model() -> None:
    s = Settings(database_url="sqlite://", nvidia_api_key="k", llm_providers="nvidia:model-a,nvidia:model-b")
    pool = get_llm_pool(s)
    assert "nvidia" in pool
    assert pool.get_llm(Pin(provider="nvidia", model="model-b")).model == "model-b"
    assert pool.get_llm(Pin(provider="nvidia", model="model-a")).model == "model-a"
