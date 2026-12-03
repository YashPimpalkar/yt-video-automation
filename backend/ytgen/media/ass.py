"""Word-pop captions as an ASS subtitle file: one event per spoken word, the active word highlighted."""

from __future__ import annotations

from ytgen.core.models import Word

HIGHLIGHT = "{\\c&H00FFFF&}"  # yellow (ASS colours are BGR)
RESET = "{\\c&HFFFFFF&}"


def fmt_time(seconds: float) -> str:
    cs = round(max(seconds, 0) * 100)
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6_000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def chunk_words(words: list[Word], max_words: int, max_gap: float = 0.6) -> list[list[Word]]:
    chunks: list[list[Word]] = []
    for w in words:
        if chunks and len(chunks[-1]) < max_words and w.start - chunks[-1][-1].end <= max_gap:
            chunks[-1].append(w)
        else:
            chunks.append([w])
    return chunks


def _clean(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ").strip().upper()


STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
    "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
    "Alignment, MarginL, MarginR, MarginV, Encoding"
)
COLOURS = "&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000"
EVENT_FORMAT = "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"


def _header(width: int, height: int) -> str:
    portrait = height > width
    size = 84 if portrait else 64
    margin_v = int(height * (0.30 if portrait else 0.08))
    style = f"Style: Pop,DejaVu Sans,{size},{COLOURS},-1,0,0,0,100,100,0,0,1,6,2,2,60,60,{margin_v},1"
    return (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {width}\nPlayResY: {height}\nWrapStyle: 0\n\n"
        f"[V4+ Styles]\n{STYLE_FORMAT}\n{style}\n\n[Events]\n{EVENT_FORMAT}\n"
    )


def build_ass(words: list[Word], width: int, height: int, max_words: int) -> str:
    lines = [_header(width, height)]
    for chunk in chunk_words(words, max_words):
        texts = [_clean(w.text) for w in chunk]
        for i, w in enumerate(chunk):
            end = chunk[i + 1].start if i + 1 < len(chunk) else w.end
            parts = [f"{HIGHLIGHT}{t}{RESET}" if j == i else t for j, t in enumerate(texts)]
            lines.append(f"Dialogue: 0,{fmt_time(w.start)},{fmt_time(end)},Pop,,0,0,0,,{' '.join(parts)}\n")
    return "".join(lines)
