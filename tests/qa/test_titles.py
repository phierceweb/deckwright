"""The `slide-title` check reads the saved package. Every case is a real saved deck."""

from __future__ import annotations

import copy
import zipfile

import pytest
from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.qa.model import Severity
from deckwright.qa.runner import run_qa
from deckwright.qa.titles import check_slide_titles
from tests.ooxml import replace_part


def _built(tmp_path, *titles: str):
    spec = tmp_path / "t.deck.yaml"
    slides = "---\n".join(f"title: {title}\nsubtitle: S\n" for title in titles)
    spec.write_text(f"theme: base\ntitle: T\nout: out/T.pptx\n---\n{slides}")
    return build_deck(spec).deck


def _edited(deck, change):
    prs = Presentation(str(deck))
    change(prs)
    prs.save(str(deck))
    return deck


def _found(deck) -> list[tuple[int, str, Severity]]:
    return [(f.slide, f.check, f.severity) for f in check_slide_titles(deck)]


def test_slides_with_titles_of_their_own_are_clean(tmp_path):
    assert check_slide_titles(_built(tmp_path, "One", "Two", "Three")) == []


def test_a_slide_whose_title_was_deleted_is_reported(tmp_path):
    def drop(prs):
        title = prs.slides[1].shapes.title._element
        title.getparent().remove(title)

    deck = _edited(_built(tmp_path, "One", "Two", "Three"), drop)
    assert _found(deck) == [(2, "slide-title", Severity.WARN)]


def test_a_title_holding_only_spaces_is_no_title(tmp_path):
    def blank(prs):
        frame = prs.slides[0].shapes.title.text_frame
        frame.clear()
        frame.paragraphs[0].add_run().text = "  "

    deck = _edited(_built(tmp_path, "One", "Two"), blank)
    assert _found(deck) == [(1, "slide-title", Severity.WARN)]


def test_a_title_broken_over_two_lines_is_named_with_its_words_apart(tmp_path):
    def break_it(prs):
        for slide in prs.slides:
            slide.shapes.title.text_frame.text = "Our\vvalues"

    (finding,) = check_slide_titles(_edited(_built(tmp_path, "One", "Two"), break_it))
    assert finding.slide == 2
    assert "'Our values'" in finding.detail


def test_a_title_used_twice_is_reported_on_the_later_slide_naming_the_first(tmp_path):
    deck = _built(tmp_path, "Results", "Method", "Results")
    (finding,) = check_slide_titles(deck)
    assert (finding.slide, finding.severity) == (3, Severity.INFO)
    assert "slide 1" in finding.detail and "Results" in finding.detail


def test_a_title_under_a_kicker_is_named_with_the_lines_apart(tmp_path):
    def stack(prs):
        for slide in prs.slides:
            slide.shapes.title.text_frame.text = "PART ONE\nResults"

    (finding,) = check_slide_titles(_edited(_built(tmp_path, "One", "Two"), stack))
    assert "'PART ONE Results'" in finding.detail


def test_an_empty_title_ahead_of_a_filled_one_does_not_hide_it(tmp_path):
    def precede(prs):
        title = prs.slides[0].shapes.title._element
        empty = copy.deepcopy(title)
        for run in list(empty.iter(qn("a:r"))):
            run.getparent().remove(run)
        title.addprevious(empty)

    assert check_slide_titles(_edited(_built(tmp_path, "One"), precede)) == []


def test_a_title_drawn_as_an_ordinary_text_box_is_not_one(tmp_path):
    """What every deck built before the title was a placeholder holds."""
    prs = Presentation()
    for words in ("One", "Two"):
        box = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(0, 0, 9, 9)
        box.name, box.text_frame.text = "s1.chrome.title", words
    prs.save(str(tmp_path / "old.pptx"))
    assert _found(tmp_path / "old.pptx") == [
        (1, "slide-title", Severity.WARN),
        (2, "slide-title", Severity.WARN),
    ]


def test_a_cover_layouts_centred_title_counts(tmp_path):
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[0]).shapes.title.text = "A cover"
    prs.save(str(tmp_path / "cover.pptx"))
    assert check_slide_titles(tmp_path / "cover.pptx") == []


def test_slides_are_numbered_as_the_show_runs_them(tmp_path):
    """A slide file keeps its name where only the show's order changes."""
    deck = _built(tmp_path, "One", "Two", "Two")
    with zipfile.ZipFile(deck) as archive:
        show = etree.fromstring(archive.read("ppt/presentation.xml"))
    order = show.find(qn("p:sldIdLst"))
    order.append(order[0])
    replace_part(deck, "ppt/presentation.xml", etree.tostring(show), deck)
    assert _found(deck) == [(2, "slide-title", Severity.INFO)]


@pytest.mark.parametrize("data", [b"", b"not a deck"])
def test_a_file_that_is_no_package_is_the_package_checks_finding(tmp_path, data):
    (tmp_path / "x.pptx").write_bytes(data)
    assert check_slide_titles(tmp_path / "x.pptx") == []


def test_qa_runs_the_check(tmp_path):
    report = run_qa(_built(tmp_path, "Same", "Same"), render=False)
    assert [f.slide for f in report.findings if f.check == "slide-title"] == [2]
