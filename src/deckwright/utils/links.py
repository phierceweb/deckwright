"""``[words](address)`` and ``*words*`` inside a line of copy: parsing them, measuring what
they show, writing a link, and escaping copy that would read as either.

A link keeps the ink its line was given, contrast-checked like the rest, and is underlined
so colour is not the only thing marking it. Office draws a hyperlink in the theme's
``hlink`` slot unless the link carries [MS-ODRAWXML]'s ``hlinkClr val="tx"``, so every
link writes that too. ``\\[`` keeps a bracket as text, and ``\\*`` an asterisk.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from itertools import groupby
from typing import Any, NamedTuple
from urllib.parse import urlsplit

from lxml import etree
from pptx.oxml.ns import qn

_ON_A_ROW = r"(?:[^\[\]\n]|\[[^\[\]\n]*\])+"
_ON_ROWS = r"(?:[^\[\]]|\[[^\[\]]*\])+"
_ADDRESS = r"(?:[^()\s]|\([^()\s]*\))*"
_HOLDING_NO_LINK = rf"(?:[^\[\]]|\[[^\[\]]*\](?!\({_ADDRESS}\)))+"
# What `urlsplit` raises on in a host: each stands for text with one of `/?#@:` in it.
_NO_HOST = "\u2047-\u2049\u2100\u2101\u2105\u2106\u2a74\ufe13\ufe16\ufe55\ufe56\ufe5f\ufe6b\uff03\uff0f\uff1a\uff1f\uff20"
# Words with a line break in them are a link only before a whole web address: other copy in
# brackets may run over a line.
_WEB = rf"(?:(?ai:https?)://[^\s()/?#\[\]{_NO_HOST}]+[/?#)]|(?ai:mailto):(?!//)[^\s()?#]*@)"
LINK = re.compile(
    rf"(?<!\\)\[(?={_ON_A_ROW}\]\(|{_HOLDING_NO_LINK}\]\((?!{_ADDRESS}\]\(){_WEB})(?P<words>{_ON_ROWS})\]"
    rf"\((?P<address>{_ADDRESS})\)"
)
WEB_SCHEMES = ("http", "https", "mailto")
HLINK_COLOR_NS = "http://schemas.microsoft.com/office/drawing/2018/hyperlinkcolor"
HLINK_COLOR_EXT = "{A12FA001-AC4F-418D-AE19-62706E023703}"
_ESCAPED = re.compile(r"\\([\[*])")
_LITERAL = r"\\\g<0>"  # what was matched, with a backslash before it
# The opening asterisk starts a word and the closing one ends a word, so `5* and 4*`, `a * b`
# and `**` are copy.
_MARK = re.compile(
    r"(?<![\w*\\])\*(?![\s*,;:!?)\]}])"
    r"(?:[^*]|(?<=\\)\*)+"
    r"(?<![\s(\[{\\])\*(?![\w*])"
)


class Span(NamedTuple):
    """Words that show alike: the address they link to, and whether they are emphasised."""

    words: str
    address: str | None
    marked: bool


def spans(text: str) -> list[Span]:
    """``text`` as it shows, in order: ``address`` is None between links, and ``marked`` True
    for the words between two asterisks, a link's among them."""
    edges = marks(text)
    out = []
    for start, end, address in _pieces(text):
        for opened, closed in edges:
            if closed < start or opened >= end:
                continue
            out.append(Span(text[start:opened], address, False))
            out.append(Span(text[max(start, opened + 1) : min(end, closed)], address, True))
            start = min(end, closed + 1)
        out.append(Span(text[start:end], address, False))
    shown = [Span(_unescape(s.words), s.address, s.marked) for s in out if s.words]
    return [part for span in shown for part in _off_the_breaks(span)] or [Span("", None, False)]


def _off_the_breaks(span: Span) -> list[Span]:
    """``span``, a link in it cut at each line break: LibreOffice drops a break inside a link."""
    if span.address is None or "\n" not in span.words:
        return [span]
    cut = [w for w in re.split(r"(\n)", span.words) if w]
    return [Span(w, None if w == "\n" else span.address, span.marked) for w in cut]


def marks(text: str) -> list[tuple[int, int]]:
    """Where each pair of asterisks that emphasises the words between them sits in ``text``.
    It is read over the words a line shows, so never over a link's address."""
    if "*" not in text:
        return []
    at = [n for start, end, _ in _pieces(text) for n in range(start, end)]
    shown = "".join(text[n] for n in at)
    return [(at[m.start()], at[m.end() - 1]) for m in _MARK.finditer(shown)]


def _pieces(text: str) -> list[tuple[int, int, str | None]]:
    """Where the words of ``text`` start and end, each with the address it links to."""
    out: list[tuple[int, int, str | None]] = []
    at = 0
    for match in LINK.finditer(text):
        out.append((at, match.start(), None))
        out.append((*match.span("words"), match["address"]))
        at = match.end()
    return [*out, (at, len(text), None)]


def plain(text: str) -> str:
    """What ``text`` shows once its links and marks are drawn: the words, without the markup."""
    return "".join(s.words for s in spans(text)) if "[" in text or "*" in text else text


def typed(runs: Iterable[tuple[str, str | None]]) -> str:
    """The copy that shows ``runs``, each its words and the address they link to: a link as
    ``[words](address)``, and a backslash before what would read as markup and is not. A link
    whose markup would not parse back is its words alone."""
    line, runs = "", list(runs)
    for address, same in groupby(runs, key=lambda run: run[1] or None):
        words = "".join(said for said, _ in same)
        markup = f"[{_ESCAPED.sub(_LITERAL, words)}]({address})"
        found = LINK.fullmatch(markup) if address and words.strip() else None
        as_link = found is not None and _unescape(found["words"]) == words
        line += markup if as_link else _escape(words)
    line, shown = unmarked(line), "".join(said for said, _ in runs)
    # A backslash that ends one run would escape the bracket that opens the next.
    return line if plain(line) == shown else unmarked(_escape(shown))


def escaped(words: str) -> str:
    """The copy that shows ``words`` as they are, whatever markup they look like."""
    return typed([(words, None)])


def join(lines: Sequence[str], by: str) -> str:
    """``lines`` of copy as one, each keeping its own links and marks and gaining none across a
    join."""
    whole = by.join(lines)
    ends, at = [], 0
    for line in lines[:-1]:
        at += len(line)
        ends.append(at)
        at += len(by)
    while made := [
        m.start() for m in LINK.finditer(whole) if any(m.start() < n < m.end() for n in ends)
    ]:
        whole = f"{whole[: made[0]]}\\{whole[made[0] :]}"
        ends = [n + (n > made[0]) for n in ends]
    return unmarked(whole, across=ends)


def unmarked(text: str, *, across: list[int] | None = None) -> str:
    """``text`` with a backslash before both asterisks of each mark in it, or of each that runs
    over one of the positions ``across``."""
    while True:
        # One escaped pair can leave an earlier asterisk facing a later one.
        found = [
            (a, b) for a, b in marks(text) if across is None or any(a < n <= b for n in across)
        ]
        if not found:
            return text
        opened, closed = found[0]
        text = f"{text[:opened]}\\{text[opened:closed]}\\{text[closed:]}"
        if across is not None:
            across = [n + (n > opened) + (n > closed) for n in across]


def unread(text: str) -> str:
    """``text``, written for a build that gave an asterisk no meaning and drew a link over a line
    break as it was typed, as copy that shows the same: a backslash before an asterisk was words
    too."""
    text = LINK.sub(lambda m: "\\" * ("\n" in m["words"]) + m[0], text)
    for start, end, _ in reversed(_pieces(text)):
        text = text[:start] + text[start:end].replace("\\*", "\\\\*") + text[end:]
    return unmarked(text)


def addresses(text: str) -> list[str]:
    """Every link address in ``text``, in order."""
    return [match["address"] for match in LINK.finditer(text)]


def web_address_problem(address: str) -> str | None:
    """Why ``address`` is not a web address a click can open, or None when it is."""
    parts = urlsplit(address)
    if parts.scheme.lower() not in WEB_SCHEMES:
        return (
            f"{address!r} is not a web address — a link opens http://, https:// or mailto:, "
            f"and anything else is run or opened as a local file"
        )
    if parts.scheme.lower() == "mailto":
        return None if "@" in parts.path else f"{address!r} names no email address"
    if not parts.netloc or any(c.isspace() for c in address):
        return f"{address!r} is not a whole address — it needs a host, and no spaces"
    return None


def link_run(run: Any, address: str) -> None:
    """Make ``run`` a hyperlink to ``address``, drawn in its own ink and underlined."""
    run.hyperlink.address = address
    run.font.underline = True
    hlink = run._r.rPr.find(qn("a:hlinkClick"))
    ext_lst = etree.SubElement(hlink, qn("a:extLst"))
    ext = etree.SubElement(ext_lst, qn("a:ext"), uri=HLINK_COLOR_EXT)
    etree.SubElement(ext, f"{{{HLINK_COLOR_NS}}}hlinkClr", nsmap={"ahyp": HLINK_COLOR_NS}, val="tx")


def _escape(words: str) -> str:
    return LINK.sub(_LITERAL, _ESCAPED.sub(_LITERAL, words))


def _unescape(text: str) -> str:
    return _ESCAPED.sub(r"\1", text)
