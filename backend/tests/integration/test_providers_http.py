"""Provider HTTP contracts with mocked APIs (respx): request shape, parsing, quota mapping."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import httpx
import pytest
import respx

from tests.integration.fakes import SCRIPT
from ytgen.core.errors import QuotaExhausted
from ytgen.core.models import Script
from ytgen.providers.footage.pexels import Pexels
from ytgen.providers.footage.pixabay import Pixabay
from ytgen.providers.llm.gemini import GeminiLLM
from ytgen.providers.llm.openai_compat import GROQ_BASE, NVIDIA_BASE, ChatLLM
from ytgen.providers.tts.gemini import GeminiTTS

GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"


@respx.mock
def test_gemini_llm_parses_json_and_sends_key_header() -> None:
    route = respx.post(f"{GEMINI}/gemini-3.5-flash:generateContent").mock(
        return_value=httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(SCRIPT)}]}}]}
        )
    )
    script = GeminiLLM("k", "gemini-3.5-flash").generate_json("p", Script)
    assert script.title == SCRIPT["title"]
    assert route.calls.last.request.headers["x-goog-api-key"] == "k"


@respx.mock
def test_gemini_quota_raises_quota_exhausted() -> None:
    respx.post(f"{GEMINI}/gemini-3.5-flash:generateContent").mock(
        return_value=httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED", "message": "quota"}})
    )
    with pytest.raises(QuotaExhausted):
        GeminiLLM("k", "gemini-3.5-flash").generate_json("p", Script)


@respx.mock
def test_groq_chat_json() -> None:
    respx.post(f"{GROQ_BASE}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(SCRIPT)}}]})
    )
    assert ChatLLM("groq", GROQ_BASE, "k", "openai/gpt-oss-120b").generate_json("p", Script).hook


@respx.mock
def test_nvidia_factory_turns_thinking_off() -> None:
    """Nemotron spends the whole token budget on hidden reasoning (empty content) unless thinking is off."""
    from ytgen.core.config import Settings
    from ytgen.core.models import Pin
    from ytgen.providers import registry

    route = respx.post(f"{NVIDIA_BASE}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(SCRIPT)}}]})
    )
    registry.load_all()
    pin = Pin(provider="nvidia", model="nvidia/nemotron-3.5-lightning-30b-a3b")
    llm = registry.create("llm", pin, Settings(database_url="sqlite://", nvidia_api_key="k"))
    llm.generate_json("p", Script)
    body = json.loads(route.calls.last.request.content)
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["model"] == "nvidia/nemotron-3.5-lightning-30b-a3b"


@respx.mock
def test_nvidia_chat_uses_max_tokens_and_model() -> None:
    route = respx.post(f"{NVIDIA_BASE}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(SCRIPT)}}]})
    )
    llm = ChatLLM(
        "nvidia", NVIDIA_BASE, "k", "mistralai/mistral-large-4-1t-a52b", max_tokens_field="max_tokens"
    )
    assert llm.generate_json("p", Script).hook
    body = json.loads(route.calls.last.request.content)
    assert body["model"] == "mistralai/mistral-large-4-1t-a52b"
    assert body["max_tokens"] == 8000 and "max_completion_tokens" not in body
    assert route.calls.last.request.headers["authorization"] == "Bearer k"


@respx.mock
def test_chat_json_tolerates_reasoning_and_fences() -> None:
    content = "<think>plan the video</think>\n```json\n" + json.dumps(SCRIPT) + "\n```"
    respx.post(f"{NVIDIA_BASE}/chat/completions").mock(
        return_value=httpx.Response(200, json={"choices": [{"message": {"content": content}}]})
    )
    assert ChatLLM("nvidia", NVIDIA_BASE, "k", "m").generate_json("p", Script).title == SCRIPT["title"]


@respx.mock
def test_nvidia_429_is_quota() -> None:
    respx.post(f"{NVIDIA_BASE}/chat/completions").mock(
        return_value=httpx.Response(429, json={"detail": "Too Many Requests"})
    )
    with pytest.raises(QuotaExhausted):
        ChatLLM("nvidia", NVIDIA_BASE, "k", "m").generate_json("p", Script)


@respx.mock
@pytest.mark.parametrize(
    "mime",
    [
        "audio/L16;codec=pcm;rate=24000",
        "audio/L16;codec=pcm;rate=24000; channels=1",  # newer TTS models add params after the rate
    ],
)
def test_gemini_tts_writes_wav_from_pcm(tmp_path: Path, mime: str) -> None:
    pcm = b"\x00\x00" * 24000  # one second of silence
    respx.post(f"{GEMINI}/gemini-3.8-flash-tts:generateContent").mock(
        return_value=httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "inlineData": {
                                        "mimeType": mime,
                                        "data": base64.b64encode(pcm).decode(),
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )
    )
    out = tmp_path / "v.wav"
    assert GeminiTTS("k", "gemini-3.8-flash-tts", "Kore").synthesize("hi", out) == pytest.approx(1.0)
    assert out.read_bytes()[:4] == b"RIFF"


@respx.mock
def test_pexels_broadens_query_when_nothing_found(tmp_path: Path) -> None:
    def search(request: httpx.Request) -> httpx.Response:
        if request.url.params["query"] == "astronaut moon surface":
            return httpx.Response(200, json={"videos": []})
        return httpx.Response(
            200,
            json={
                "videos": [
                    {
                        "id": 7,
                        "duration": 9,
                        "video_files": [
                            {
                                "link": "https://v/7.mp4",
                                "width": 1080,
                                "height": 1920,
                                "file_type": "video/mp4",
                            }
                        ],
                    }
                ]
            },
        )

    respx.get("https://api.pexels.com/videos/search").mock(side_effect=search)
    respx.get("https://v/7.mp4").mock(return_value=httpx.Response(200, content=b"mp4data"))
    p = Pexels("k")
    choice = p.find_clip("astronaut moon surface", "portrait", 5, set())
    assert choice.id == "7"
    out = tmp_path / "c.mp4"
    p.download(choice, out)
    assert out.read_bytes() == b"mp4data"


@respx.mock
def test_pixabay_sends_key_broadens_query_and_downloads(tmp_path: Path) -> None:
    seen: list[str] = []

    def search(request: httpx.Request) -> httpx.Response:
        assert request.url.params["key"] == "pk"
        seen.append(request.url.params["q"])
        if request.url.params["q"] == "astronaut moon surface":
            return httpx.Response(200, json={"total": 0, "totalHits": 0, "hits": []})
        hit = {
            "id": 42,
            "tags": "astronaut, moon, space",
            "duration": 11,
            "videos": {
                "large": {"url": "https://cdn/42/l.mp4", "width": 3840, "height": 2160},
                "medium": {"url": "https://cdn/42/m.mp4", "width": 1920, "height": 1080},
            },
        }
        return httpx.Response(200, json={"total": 1, "totalHits": 1, "hits": [hit]})

    respx.get("https://pixabay.com/api/videos/").mock(side_effect=search)
    respx.get("https://cdn/42/m.mp4").mock(return_value=httpx.Response(200, content=b"mp4data"))
    p = Pixabay("pk")
    choice = p.find_clip("astronaut moon surface", "landscape", 5, set())
    assert seen == ["astronaut moon surface", "astronaut moon"]
    assert (choice.id, choice.width, choice.height) == ("42", 1920, 1080)
    out = tmp_path / "c.mp4"
    p.download(choice, out)
    assert out.read_bytes() == b"mp4data"


@respx.mock
def test_pixabay_rate_limit_is_quota() -> None:
    respx.get("https://pixabay.com/api/videos/").mock(
        return_value=httpx.Response(429, text="API rate limit exceeded", headers={"Retry-After": "60"})
    )
    with pytest.raises(QuotaExhausted) as e:
        Pixabay("pk").find_clip("sky", "portrait", 5, set())
    assert e.value.api == "pixabay"
    assert e.value.retry_after == 60
