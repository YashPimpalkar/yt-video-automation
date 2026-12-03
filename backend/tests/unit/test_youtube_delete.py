import httpx
import pytest
import respx

from ytgen.core.config import Settings
from ytgen.providers.upload.youtube import YouTube

VIDEOS = "https://www.googleapis.com/youtube/v3/videos"


@pytest.fixture
def yt(monkeypatch: pytest.MonkeyPatch) -> YouTube:
    monkeypatch.setattr(YouTube, "_headers", lambda self: {"Authorization": "Bearer t"})
    return YouTube(Settings(database_url="sqlite://"))


@respx.mock
def test_delete_removes_the_video(yt: YouTube) -> None:
    route = respx.delete(VIDEOS, params={"id": "abc"}).mock(return_value=httpx.Response(204))
    yt.delete("abc")
    assert route.called


@respx.mock
def test_delete_of_a_video_already_gone_is_fine(yt: YouTube) -> None:
    respx.delete(VIDEOS, params={"id": "abc"}).mock(return_value=httpx.Response(404, json={"error": {}}))
    yt.delete("abc")
