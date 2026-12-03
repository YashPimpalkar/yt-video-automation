from ytgen.core.models import TopicIdea
from ytgen.stages.topics import dedupe, normalize_title, pick_top


def _idea(title: str, score: int = 5) -> TopicIdea:
    return TopicIdea(title=title, angle="a", formats=["short"], score=score, reason="r")


def test_normalize_title() -> None:
    assert normalize_title("  5 AI Tools — You NEED in 2027!! ") == "5 ai tools you need in 2027"


def test_dedupe_against_history_and_itself() -> None:
    ideas = [_idea("AI tools you need"), _idea("ai TOOLS you need!"), _idea("Black holes"), _idea("Old one")]
    kept = dedupe(ideas, existing={"old one"})
    assert [i.title for i in kept] == ["AI tools you need", "Black holes"]


def test_pick_top_by_score_stable() -> None:
    ideas = [_idea("a", 5), _idea("b", 9), _idea("c", 9), _idea("d", 1)]
    assert [i.title for i in pick_top(ideas, 2)] == ["b", "c"]
