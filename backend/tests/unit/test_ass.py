from ytgen.core.models import Word
from ytgen.media.ass import build_ass, chunk_words, fmt_time


def _w(text: str, start: float, end: float) -> Word:
    return Word(text=text, start=start, end=end)


def test_fmt_time() -> None:
    assert fmt_time(0) == "0:00:00.00"
    assert fmt_time(3723.456) == "1:02:03.46"


def test_chunk_words_by_size_and_gap() -> None:
    words = [_w("a", 0, 0.2), _w("b", 0.2, 0.4), _w("c", 0.4, 0.6), _w("d", 0.6, 0.8), _w("e", 2.0, 2.2)]
    chunks = chunk_words(words, max_words=3, max_gap=0.6)
    assert [[w.text for w in c] for c in chunks] == [["a", "b", "c"], ["d"], ["e"]]


def test_build_ass_one_event_per_word_with_highlight() -> None:
    words = [_w("hello", 0, 0.5), _w("world", 0.5, 1.0)]
    ass = build_ass(words, width=1080, height=1920, max_words=3)
    assert "PlayResX: 1080" in ass and "PlayResY: 1920" in ass
    events = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert len(events) == 2
    assert "{\\c&H00FFFF&}HELLO{\\c&HFFFFFF&} WORLD" in events[0]
    assert "0:00:00.50,0:00:01.00" in events[1]


def test_build_ass_escapes_braces() -> None:
    ass = build_ass([_w("{x}", 0, 1)], width=1920, height=1080, max_words=6)
    assert "{X}" not in ass.split("[Events]")[1].replace("{\\c", "")
