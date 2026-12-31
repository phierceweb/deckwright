"""`deckwright new` — the deck you get before you know the wire format."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from pptx import Presentation

from deckwright.compile import build_deck
from deckwright.compile.scaffold import SCAFFOLD_WORDS, _spec_text, new_deck, slug_and_title
from deckwright.errors import SpecError, ThemeError
from deckwright.qa.placeholder import _hit
from deckwright.theme.load import load_theme
from deckwright.theme.model import Theme
from deckwright.utils.links import plain

import deckwright.theme as _theme_pkg

_THEMES = Path(_theme_pkg.__file__).parent / "builtin"


@pytest.fixture
def elsewhere(tmp_path, monkeypatch):
    """A working directory of its own. The theme directory is read relative to the process,
    so a scaffold built outside the repo needs it named."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(_THEMES))
    return tmp_path


def test_the_scaffold_builds(elsewhere):
    """The whole promise. A scaffold that stops compiling is worse than none — the
    first thing an author meets would be a build error in code they did not write."""
    made = new_deck("Q4 Review", root=elsewhere / "authoring")
    assert made.built is not None
    assert len(Presentation(str(made.built.deck)).slides) == 8


def test_the_scaffold_builds_at_the_room_its_own_comment_offers(elsewhere):
    spec = new_deck("Q4 Review", root=elsewhere / "authoring", build=False).spec
    text = spec.read_text()
    assert text.count("\n# room: 5 ") == 1
    spec.write_text(text.replace("\n# room: 5 ", "\nroom: 5 "))
    assert build_deck(spec).slides == 8


@pytest.mark.parametrize(
    "title",
    [
        "Q4 Review",
        "Customer Retention Strategy",
        "Annual Security Posture Review",
        "Enterprise Cloud Transformation Roadmap",
        "Platform Reliability And Incident Response Review",
        "Quarterly Business Review For The Northern Region Team",
        "A Rather Long Deck Title About Operational Excellence Program",
    ],
)
def test_the_scaffold_builds_whatever_the_title_is(title, elsewhere):
    """The cover's title box is written once and the title is whatever was typed. Size
    that box for one line and every title that wraps trips the chrome overflow guard —
    which is `deckwright new` failing on the deck names people actually use."""
    made = new_deck(title, root=elsewhere / "authoring")
    assert made.built is not None
    assert len(Presentation(str(made.built.deck)).slides) == 8


def test_a_title_yaml_would_read_as_syntax_survives_into_the_deck(elsewhere):
    """An unquoted `title: Q4 Review: Growth` is not a mapping value — the scaffold
    would write a spec that cannot be parsed at all."""
    made = new_deck("Q4 Review: Growth And Churn", root=elsewhere / "authoring")
    config = yaml.safe_load(made.spec.read_text().split("\n---\n")[0])
    assert config["title"] == "Q4 Review: Growth And Churn"
    cover = Presentation(str(made.built.deck)).slides[0]
    assert "Q4 Review: Growth And Churn" in [
        s.text_frame.text for s in cover.shapes if s.has_text_frame
    ]


@pytest.mark.parametrize("name", ["../escape hatch", "Q1/Q2 Review", "a/../../b"])
def test_a_deck_name_never_writes_outside_the_root_it_was_given(name, elsewhere):
    root = elsewhere / "authoring"
    made = new_deck(name, root=root, build=False)
    assert made.spec.parent.parent.resolve() == root.resolve()


def test_a_failed_build_frees_the_name_it_just_wrote(elsewhere):
    """Leave the spec behind and the retry meets 'already exists' instead of the
    error that stopped it — one typo and the name is spent."""
    root = elsewhere / "authoring"
    with pytest.raises(ThemeError):
        new_deck("Q4 Review", root=root, theme="no-such-theme")
    assert not (root / "q4-review").exists()
    assert new_deck("Q4 Review", root=root).built is not None


def test_the_spec_lands_under_the_deck_s_own_directory(elsewhere):
    made = new_deck("Q4 Review", root=elsewhere / "authoring", build=False)
    assert made.spec == elsewhere / "authoring" / "q4-review" / "q4-review.deck.yaml"


def test_nothing_is_built_when_the_build_is_declined(elsewhere):
    made = new_deck("Q4 Review", root=elsewhere / "authoring", build=False)
    assert made.built is None
    assert made.spec.is_file()


def test_an_existing_deck_is_never_overwritten(elsewhere):
    """A scaffold is the one command that would destroy work by succeeding."""
    new_deck("Q4 Review", root=elsewhere / "authoring", build=False)
    with pytest.raises(SpecError, match="already exists"):
        new_deck("q4-review", root=elsewhere / "authoring", build=False)


def test_the_theme_reaches_the_spec(elsewhere):
    made = new_deck("D", root=elsewhere / "authoring", theme="motion", build=False)
    assert "theme: motion" in made.spec.read_text()


def test_the_scaffold_says_what_to_change_on_every_slide(elsewhere):
    """Comments are the documentation an author has in hand; a bare spec is a wall."""
    made = new_deck("D", root=elsewhere / "authoring", build=False)
    text = made.spec.read_text()
    slides = text.split("\n---\n")[1:]
    assert len(slides) == 8
    assert [s[:1] for s in slides] == ["#"] * 8


@pytest.mark.parametrize(
    "name, slug, title",
    [
        ("Q4 Review", "q4-review", "Q4 Review"),
        ("q4-review", "q4-review", "Q4 Review"),
        ("q4_review", "q4-review", "Q4 Review"),
        ("  spaced  out  ", "spaced-out", "Spaced Out"),
        # str.title() would give 'Ml Pipeline'; an acronym keeps the case it was typed in.
        ("ML-pipeline", "ml-pipeline", "ML Pipeline"),
    ],
)
def test_a_name_gives_the_same_deck_however_it_is_typed(name, slug, title):
    assert slug_and_title(name) == (slug, title)


@pytest.mark.parametrize("name", ["", "   ", "-", "__", "!!!", "//"])
def test_a_nameless_deck_is_refused(name):
    with pytest.raises(SpecError, match="a deck needs a name"):
        slug_and_title(name)


def test_every_slide_of_the_scaffold_holds_a_phrase_qa_looks_for(elsewhere):
    """A slide left as it was has to be named, and a phrase no slide holds can never match.
    Read off the slides: the header above them repeats every title."""
    built = new_deck("Demo Deck", root=elsewhere / "authoring").built
    said = [_words(slide) for slide in Presentation(str(built.deck)).slides]
    assert [n for n, text in enumerate(said, 1) if not any(w in text for w in SCAFFOLD_WORDS)] == []
    assert [w for w in SCAFFOLD_WORDS if not any(w in text for text in said)] == []


def _words(slide) -> str:
    return "\n".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame)


def test_no_placeholder_needle_appears_in_copy_this_repo_itself_writes():
    """The other half of the selection rule: a needle that also matches the library's own
    example decks makes `deckwright qa` cry wolf on the decks shipped to demonstrate it.
    `_hit` is the whole needle set, regexes included — the phrases are only half of it."""
    repo = Path(__file__).resolve().parents[2]
    examples = sorted((repo / "examples").rglob("*.deck.yaml"))
    exercises = sorted((repo / "src" / "deckwright" / "conform").glob("*.py"))
    assert examples, "no example deck was swept — the glob no longer finds them"
    assert exercises, "no conform exercise was swept — the glob no longer finds them"
    collisions = [
        (source.name, hit) for source in examples + exercises if (hit := _hit(source.read_text()))
    ]
    assert not collisions, f"a placeholder needle collides with the repo's own copy: {collisions}"


def test_the_header_asks_the_four_facts_and_lists_the_slides_it_wrote(elsewhere):
    """The plan above the deck is what an author copies, so it has to be this deck's."""
    made = new_deck("Open On Sundays", root=elsewhere / "authoring", build=False)
    header, *slides = made.spec.read_text().split("\n---\n")
    for fact in ("In the room:", "Afterwards they:", "It runs:", "Presented or read:"):
        assert header.count(f"#   {fact}") == 1
    titles = [plain(yaml.safe_load(s)["title"]) for s in slides]
    rows = [line for line in header.splitlines() if re.match(r"#   \d  ", line)]
    assert [row[7:50].rstrip() for row in rows] == titles


@pytest.mark.parametrize(
    ("chrome", "title", "statement"),
    [("", 50, 33), ("chrome:\n  title: {at: {cols: left-half}}\n", 24, 33)],
)
def test_the_header_says_how_long_a_line_the_theme_holds(elsewhere, chrome, title, statement):
    theme = elsewhere / "narrow.theme.yaml"
    theme.write_text((_THEMES / "base.yaml").read_text() + chrome)
    assert (
        f"# A line on {theme} holds about {title} characters as a title and {statement} as a "
        f"statement."
    ) in _spec_text("q", "Q", str(theme)).splitlines()


def test_the_docs_print_the_deck_new_writes():
    authoring = (Path(__file__).resolve().parents[2] / "docs" / "authoring.md").read_text()
    printed = authoring.split("## A complete deck, start to finish")[1].split("```yaml\n")[1]
    assert printed.split("```")[0] == _spec_text("open-on-sundays", "Open On Sundays", "base")


def test_the_two_slides_that_link_to_each_other_are_cut_together(elsewhere):
    """The comment on the third slide says so; the build is what holds it."""
    made = new_deck("Demo Deck", root=elsewhere / "authoring", build=False)
    header, *slides = made.spec.read_text().split("\n---\n")
    made.spec.write_text("\n---\n".join([header, *slides[:7]]))
    with pytest.raises(SpecError, match="'goto: counts' names no slide"):
        build_deck(made.spec)
    made.spec.write_text("\n---\n".join([header, *slides[:2], *slides[3:7]]))
    assert build_deck(made.spec).slides == 6


def test_the_header_names_the_theme_s_grounds_and_canvas(elsewhere):
    header = [line for line in _spec_text("q", "Q", "base").splitlines() if line.startswith("# ")]
    assert "# The canvas is 13.333 x 7.5in; a box's percents are of it." in header
    assert any(
        line.startswith("# Grounds on base: page FFFFFF (light), inverse 12161B (dark)")
        for line in header
    )


def test_the_scaffold_marks_no_words_a_theme_would_not_set_apart(elsewhere, monkeypatch):
    """On a theme whose display line is bold, over artwork no one accent is read against."""
    from deckwright.layouts.registry import SlideCtx
    from deckwright.qa.emphasis import check_emphasis
    from deckwright.utils.shapes import Emphasis

    marked = "title: Vote for *ten Sundays*, from March"
    assert marked in _spec_text("d", "D", "base")
    monkeypatch.setattr(SlideCtx, "emphasis_at", lambda self, box: Emphasis())
    assert marked in _spec_text("d", "D", "base"), "bold is enough where the line is not"
    style = replace(load_theme("base").style("display"), bold=True)
    was = Theme.style
    monkeypatch.setattr(
        Theme, "style", lambda self, rung: style if rung == "display" else was(self, rung)
    )
    text = _spec_text("d", "D", "base")
    assert "title: Vote for ten Sundays, from March" in text and "asterisks" not in text
    made = new_deck("D", root=elsewhere / "authoring")
    assert check_emphasis(json.loads(made.built.manifest.read_text()), load_theme("base")) == []
