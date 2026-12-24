"""Chinese, Japanese and Korean text: which characters they are, and where a line may break.

Ideographs, kana, hangul and fullwidth forms are drawn on the em square, so one advance
covers every face. Halfwidth katakana is charged the same: some faces draw it full width.
Line-break classes follow W3C JLREQ and UAX #14, pinned against LibreOffice's renders in
``tests/utils/test_cjk.py``.
"""

from __future__ import annotations

import unicodedata

CJK_EM = 1.0

_BLOCKS = (
    (0x1100, 0x11FF),  # Hangul Jamo
    (0x2E80, 0x2FDF),  # CJK radicals, Kangxi radicals
    (0x3000, 0x303F),  # CJK symbols and punctuation
    (0x3040, 0x30FF),  # Hiragana, Katakana
    (0x3100, 0x312F),  # Bopomofo
    (0x3130, 0x318F),  # Hangul compatibility Jamo
    (0x31F0, 0x31FF),  # Katakana phonetic extensions
    (0x3200, 0x33FF),  # enclosed CJK, CJK compatibility
    (0x3400, 0x4DBF),  # CJK unified ideographs extension A
    (0x4E00, 0x9FFF),  # CJK unified ideographs
    (0xAC00, 0xD7A3),  # Hangul syllables
    (0xF900, 0xFAFF),  # CJK compatibility ideographs
    (0xFE30, 0xFE4F),  # CJK compatibility forms
    (0xFF01, 0xFFDC),  # fullwidth forms, halfwidth katakana and hangul
    (0xFFE0, 0xFFE6),  # fullwidth signs
    (0x20000, 0x3FFFF),  # supplementary ideographic planes
)
_HANGUL = ((0x1100, 0x11FF), (0x3130, 0x318F), (0xAC00, 0xD7A3), (0xFFA0, 0xFFDC))
_KANA = ((0x3040, 0x30FF), (0x31F0, 0x31FF), (0xFF66, 0xFF9F))
_HAN = (
    (0x2E80, 0x2FDF),  # radicals
    (0x3005, 0x3007),  # 々 〆 〇
    (0x3021, 0x3029),  # Hangzhou numerals
    (0x3038, 0x303B),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x20000, 0x3FFFF),
)

_TRADITIONAL = ("tw", "hk", "mo")
# ISO 639-3 codes for Chinese languages written in Han characters.
_CHINESE = frozenset(
    {
        "zh",
        "cmn",
        "yue",
        "wuu",
        "hak",
        "nan",
        "gan",
        "hsn",
        "cjy",
        "cdo",
        "cpx",
        "czh",
        "czo",
        "mnp",
        "lzh",
    }
)

# JLREQ cl-02, 05-11: closing brackets, full stops and commas, dividing punctuation,
# middle dots, iteration marks, the prolonged sound mark and small kana.
NO_START = frozenset(
    "）〕］｝〉》」』】〙〗〟’”｠»)]}"
    "、。，．,.・：；:;？！?!‼⁇⁈⁉"
    "ヽヾゝゞ々〻ー"
    "ぁぃぅぇぉっゃゅょゎゕゖァィゥェォッャュョヮヵヶㇰㇱㇲㇳㇴㇵㇶㇷㇸㇹㇺㇻㇼㇽㇾㇿ"
)
# JLREQ cl-01: opening brackets.
NO_END = frozenset("（〔［｛〈《「『【〘〖〝‘“｟«([{")
# Hung past the line's end rather than carried to the next line with the character before.
HANG = frozenset("、。，．")
# UAX #14 GL: spaces a line never breaks at — no-break, figure and narrow no-break.
NO_BREAK_SPACE = frozenset("\u00a0\u2007\u202f")
# UAX #14 HY and BA hyphens: never a line's first character (LB21), and still breakable
# before a no-break space that follows one (LB12a).
_HYPHENS = frozenset("-\u2010\u2013")


def _within(ch: str, blocks: tuple[tuple[int, int], ...]) -> bool:
    code = ord(ch)
    return any(lo <= code <= hi for lo, hi in blocks)


def is_cjk(ch: str) -> bool:
    """Whether ``ch`` is a CJK character drawn on the em square."""
    return _within(ch, _BLOCKS) and not unicodedata.combining(ch)


def is_hangul(ch: str) -> bool:
    return _within(ch, _HANGUL)


def is_kana(ch: str) -> bool:
    return _within(ch, _KANA)


def is_han(ch: str) -> bool:
    return _within(ch, _HAN)


def carries_cjk(text: str) -> bool:
    return any(is_cjk(ch) for ch in text)


def names_script(text: str) -> bool:
    """Whether ``text`` holds Han, kana or hangul, which fullwidth forms and punctuation do not."""
    return any(is_han(ch) or is_kana(ch) or is_hangul(ch) for ch in text)


def script_of(lang: str | None) -> str | None:
    """The ``type.ea`` script a BCP 47 tag is written in, or None for a non-CJK one.

    Read by subtag: ``yue-Hant-HK`` is Traditional by its script, ``zh-TW`` by its region.
    """
    subtags = (lang or "").replace("_", "-").lower().split("-")
    primary, rest = subtags[0], subtags[1:]
    if primary in ("ja", "ko"):
        return primary
    if primary not in _CHINESE:
        return None
    return "zh-Hant" if "hant" in rest or any(r in _TRADITIONAL for r in rest) else "zh-Hans"


def atoms(text: str) -> list[str]:
    """``text`` cut where a line may break, breakable whitespace kept as atoms of its own.

    Each ideograph, kana and fullwidth character is its own atom; a run of Latin letters or
    of hangul is one, since Korean breaks at spaces. A character that may not start a line
    joins the atom before it, and one that may not end a line joins the atom after it.
    """
    out: list[str] = []
    word = ""
    for ch in text:
        if ch.isspace() and not is_cjk(ch) and ch not in NO_BREAK_SPACE:
            if word:
                out.append(word)
                word = ""
            out.append(ch)
        elif is_cjk(ch) and not is_hangul(ch):
            if word:
                out.append(word)
                word = ""
            out.append(ch)
        else:
            word += ch
    if word:
        out.append(word)
    return glue(out)


def glue(pieces: list[str]) -> list[str]:
    """``pieces`` with one that may not start a line joined to the piece before it, and the
    piece after one that may not end a line joined to it. A no-break space does neither, a
    hyphen may not start one; breakable whitespace joins nothing."""
    glued: list[str] = []
    for piece in pieces:
        if glued and not breakable(piece) and not breakable(glued[-1]):
            first, last = piece[0], glued[-1][-1]
            if (
                first in NO_START
                or first in _HYPHENS
                or last in NO_END
                or last in NO_BREAK_SPACE
                or (first in NO_BREAK_SPACE and last not in _HYPHENS)
            ):
                glued[-1] += piece
                continue
        glued.append(piece)
    return glued


def breakable(piece: str) -> bool:
    """Whether ``piece`` is whitespace a line may break at."""
    return piece.isspace() and not NO_BREAK_SPACE.issuperset(piece)
