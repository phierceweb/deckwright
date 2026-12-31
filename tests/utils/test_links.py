"""`[words](address)` and `*words*` markup: what they parse to, what a line shows once drawn, and
the copy that shows a line as it is."""

from urllib.parse import urlsplit

import pytest

from deckwright.utils.links import addresses, escaped, join, plain, spans, typed, unread
from deckwright.utils.text import overlong_word, text_em, wrapped_lines


def test_a_line_splits_into_runs_around_each_link():
    assert spans("Read [the guide](https://x.io/g) and [mail](mailto:a@b.c).") == [
        ("Read ", None, False),
        ("the guide", "https://x.io/g", False),
        (" and ", None, False),
        ("mail", "mailto:a@b.c", False),
        (".", None, False),
    ]


def test_an_escaped_bracket_is_text_and_not_a_link():
    assert spans(r"see \[1](x) here") == [("see [1](x) here", None, False)]
    assert plain(r"see \[1](x) here") == "see [1](x) here"


def test_a_line_shows_its_words_without_the_markup():
    assert plain("Read [the guide](https://x.io/g) first") == "Read the guide first"
    assert addresses("[a](https://a.io) and [b](https://b.io)") == ["https://a.io", "https://b.io"]


def test_brackets_with_a_space_in_the_address_are_not_a_link():
    assert plain("a [note](see below) here") == "a [note](see below) here"


def test_a_link_is_measured_by_its_words():
    """An address is never drawn, so it can neither widen a line nor be an overlong word."""
    marked = "Read [the guide](https://example.com/a/very/long/address/indeed) first"
    shown = "Read the guide first"
    assert text_em(marked, "Calibri") == text_em(shown, "Calibri")
    assert wrapped_lines(marked, width_in=2.0, size_pt=18, face="Calibri") == wrapped_lines(
        shown, width_in=2.0, size_pt=18, face="Calibri"
    )
    assert overlong_word(marked, width_in=2.0, size_pt=18, face="Calibri") is None


@pytest.mark.parametrize(
    ("typed_as", "marked"),
    [
        ("Ask *what they had* in common.", ["what they had"]),
        ("*Ask* what they *had*.", ["Ask", "had"]),
        ("“*Ask*”, she said (*twice*)", ["Ask", "twice"]),
        ("“There has been\n*except among\nthe persons* who drank”", ["except among\nthe persons"]),
        ("*see [the map](https://x.io/a*b*c) now*", ["see ", "the map", " now"]),
        ("[*the map*](https://x.io)", ["the map"]),
        (r"*5\* hotels*", ["5* hotels"]),
        ("5* hotels and 4* motels", []),
        ("a * b * c", []),
        ("2*3*4", []),
        ("a*b* and 2*3*.", []),
        ("*a*b and *2*3", []),
        ("**bold** and ***bolder***", []),
        ("one * alone, and *this", []),
        ("*, or this*", []),
        (r"\*so\*", []),
        ("[map](https://x.io/*a*)", []),
    ],
)
def test_words_between_two_asterisks_are_marked_and_an_asterisk_with_no_partner_is_copy(
    typed_as, marked
):
    assert [s.words for s in spans(typed_as) if s.marked] == marked


@pytest.mark.parametrize(
    ("typed_as", "shown"),
    [
        ("Ask *what they had* in common.", "Ask what they had in common."),
        ("*see [the map](https://x.io/a*b*c) now*", "see the map now"),
        ("5* hotels and 4* motels", "5* hotels and 4* motels"),
        ("**bold**", "**bold**"),
        (r"\*so\* and *so*", "*so* and so"),
        ("*", "*"),
    ],
)
def test_a_line_shows_its_marked_words_without_their_asterisks(typed_as, shown):
    assert plain(typed_as) == shown


def test_a_marked_line_is_measured_by_its_words():
    assert text_em("Ask *what they had*", "Calibri") == text_em("Ask what they had", "Calibri")


@pytest.mark.parametrize(
    ("shown", "copy"),
    [
        ("*note* and 5* x", r"\*note\* and 5* x"),
        ("5* hotels, 4* motels, a * b", "5* hotels, 4* motels, a * b"),
        ("a *b* c* d", r"a \*b\* c* d"),
        ("[1](x) then *so*", r"\[1](x) then \*so\*"),
        (r"C:\*so*", r"C:\\*so*"),
        (r"a typed \* and \[", r"a typed \\* and \\["),
    ],
)
def test_words_that_would_read_as_markup_are_escaped_and_the_rest_left(shown, copy):
    assert escaped(shown) == copy
    assert plain(copy) == shown


def test_asterisks_either_side_of_a_link_are_escaped_and_the_link_kept():
    runs = [("*see ", None), ("the map", "https://x.io"), ("* now", None)]
    assert typed(runs) == r"\*see [the map](https://x.io)\* now"


def test_one_link_cut_into_several_runs_is_one_link():
    runs = [("the ", "https://x.io"), ("map", "https://x.io"), (" now", None)]
    assert typed(runs) == "[the map](https://x.io) now"


def test_lines_joined_keep_their_own_marks_and_gain_none_between_them():
    assert join(["a *b", "c* d"], " ") == r"a \*b c\* d"
    assert join(["a *b* c", "*d*"], " ") == "a *b* c *d*"


_ADDRESS = "https://example.com/reference/" + "a" * 80


def test_an_escaped_bracket_is_measured_as_the_markup_it_draws():
    """`\\[1](…)` draws its whole address, so it must not be measured as a link's words."""
    escaped = wrapped_lines(rf"\[1]({_ADDRESS})", width_in=2, size_pt=18, face="Calibri")
    braces = wrapped_lines(f"{{1}}({_ADDRESS})", width_in=2, size_pt=18, face="Calibri")
    assert escaped == braces > 1


def test_shown_text_is_measured_as_written_when_links_are_off():
    """qa measures a manifest line, already the words shown or a literal code line."""
    literal = f"See [docs]({_ADDRESS})"
    assert wrapped_lines(literal, width_in=2, size_pt=18, links=False) == wrapped_lines(
        f"See {{docs}}({_ADDRESS})", width_in=2, size_pt=18
    )
    assert text_em(literal, links=False) == text_em(rf"See \[docs]({_ADDRESS})")


def test_an_address_may_hold_balanced_parentheses_and_words_may_hold_brackets():
    assert spans("See [Mercury](https://en.wikipedia.org/wiki/Mercury_(planet)).") == [
        ("See ", None, False),
        ("Mercury", "https://en.wikipedia.org/wiki/Mercury_(planet)", False),
        (".", None, False),
    ]
    assert spans("note [[1]](https://example.com/n1)") == [
        ("note ", None, False),
        ("[1]", "https://example.com/n1", False),
    ]


@pytest.mark.parametrize(
    ("text", "copy", "shows"),
    [
        (r"say *so* now", r"say \*so\* now", "say *so* now"),
        (r"\*so\*", r"\\*so\\*", r"\*so\*"),
        (r"\\*so", r"\\\*so", r"\\*so"),
        (r"\*so* or *no*", r"\\*so* or \*no\*", r"\*so* or *no*"),
        (r"4 * 5 \ 6", r"4 * 5 \ 6", r"4 * 5 \ 6"),
        (r"\*a [\*b](https://e.com/\*c)", r"\\*a [\\*b](https://e.com/\*c)", r"\*a \*b"),
        (r"\*a [b\*](https://e.com/c)", r"\\*a [b\\*](https://e.com/c)", r"\*a b\*"),
    ],
    ids=["a pair", "backslashes", "two together", "one of each", "neither", "a link", "its end"],
)
def test_the_words_of_a_build_that_read_no_asterisks_show_as_they_did(text, copy, shows):
    """v0.19.0 drew every asterisk, and a backslash before one, as they were typed."""
    assert unread(text) == copy
    assert "".join(span.words for span in spans(copy)) == shows
    assert not any(span.marked for span in spans(copy))


@pytest.mark.parametrize(
    ("typed_as", "shown", "links"),
    [
        ("See [the\ntide](https://x.io/t) first", "See the\ntide first", ["https://x.io/t"]),
        ("[a\nb\nc](mailto:a@b.c)", "a\nb\nc", ["mailto:a@b.c"]),
        ("[see [the\nmap] here](HTTPS://X.io)", "see [the\nmap] here", ["HTTPS://X.io"]),
        ("[a\nb](see below)", "[a\nb](see below)", []),
        ("[a\nb](below)", "[a\nb](below)", []),
        ("[a\nb](https://)", "[a\nb](https://)", []),
        ("[a\nb](https://x[)", "[a\nb](https://x[)", []),
        ("[a\nb](mailto:me)", "[a\nb](mailto:me)", []),
        ("[a\nb](mailto://[x@b)", "[a\nb](mailto://[x@b)", []),
        ("[a\nb]\n(https://x.io)", "[a\nb]\n(https://x.io)", []),
        ("\\[a\nb](https://x.io)", "[a\nb](https://x.io)", []),
    ],
)
def test_a_link_may_run_over_a_line_break_before_a_whole_web_address(typed_as, shown, links):
    """Anything else in brackets across a break is copy, and is never refused as a bad link."""
    assert plain(typed_as) == shown
    assert addresses(typed_as) == links
    assert plain(escaped(shown)) == shown


def test_a_break_in_a_link_is_a_run_of_its_own_and_no_link():
    assert spans("*see [the\ntide](https://x.io) now*") == [
        ("see ", None, True),
        ("the", "https://x.io", True),
        ("\n", None, True),
        ("tide", "https://x.io", True),
        (" now", None, True),
    ]


@pytest.mark.parametrize(
    ("lines", "joined"),
    [
        (["see [the", "docs](https://x.com/a)"], "see \\[the\ndocs](https://x.com/a)"),
        (["[a", "b](https://x.com/a)", "c"], "\\[a\nb](https://x.com/a)\nc"),
        (["[a", "b](https://x.com) [c", "d](https://x.com)"],)
        + ("\\[a\nb](https://x.com) \\[c\nd](https://x.com)",),
        (["[a](https://x.com)", "[b](https://x.com)"], "[a](https://x.com)\n[b](https://x.com)"),
        (["[a\nb](https://x.com)", "c"], "[a\nb](https://x.com)\nc"),
        (["[a", "b](https://x.com)[c](https://x.com)", "d"],)
        + ("\\[a\nb](https://x.com)[c](https://x.com)\nd",),
    ],
)
def test_joined_lines_gain_no_link(lines, joined):
    assert join(lines, "\n") == joined


def test_copy_of_an_older_build_keeps_a_link_over_a_break_as_it_was_drawn():
    said = "[one](https://x.com) *so* [two\n*rows*](https://x.com/*q*)"
    assert unread(said) == (
        "[one](https://x.com) \\*so\\* \\[two\n\\*rows\\*](https://x.com/\\*q\\*)"
    )


@pytest.mark.parametrize(
    ("said", "opened"),
    [
        ("[see\n[guide](https://a.com/x) or\nmail](https://b.org)", ["https://a.com/x"]),
        ("[see\n[guide] or\nmail](https://b.org)", ["https://b.org"]),
        ("[see\n[a](b c) or\nmail](https://b.org)", ["https://b.org"]),
        ("[see [guide](https://a.com/x) or mail](https://b.org)", ["https://b.org"]),
        ("[a\nb](mailto:a@b.co[g](https://a.co))", ["https://a.co"]),
        ("[a\nb](https://\u2100.com/)", []),
        ("[a\nb](https://\uff20.com/)", []),
        ("[a\nb](https://m\u00fcnchen.de/)", ["https://m\u00fcnchen.de/"]),
    ],
)
def test_words_over_a_break_take_no_link_from_inside_them_and_none_no_click_opens(said, opened):
    assert addresses(said) == opened


@pytest.mark.parametrize(
    "address",
    [
        "https://a(\u2100)b.com/",
        "https://a(]x)/",
        "https://a(b)/",
        "http\u017f://x.com/",
        "ma\u0130lto:a@b.co",
    ],
)
def test_words_over_a_break_are_as_typed_before_what_only_starts_like_an_address(address):
    assert addresses(f"[a\nb]({address})") == []


def test_every_host_urlsplit_refuses_is_named():
    """One that it raises on, over a break, was drawn as typed and would stop the build."""
    for code in range(0x80, 0x110000):
        try:
            urlsplit(f"https://{chr(code)}.com/")
        except ValueError:
            assert addresses(f"[a\nb](https://{chr(code)}.com/)") == [], hex(code)
