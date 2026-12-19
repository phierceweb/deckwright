"""What the saved file says of itself: its own title and counts, and nothing of the file it
was built on."""

from __future__ import annotations

import zipfile

import pytest
from lxml import etree
from pptx import Presentation

from deckwright.compile import build_deck

_EXTENDED = "{http://schemas.openxmlformats.org/officeDocument/2006/extended-properties}"


def _build(tmp_path, head: str, slides: str = "title: A\n", theme: str = "base"):
    spec = tmp_path / "d.deck.yaml"
    spec.write_text(f"theme: {theme}\n{head}out: out/D.pptx\n---\n{slides}")
    return build_deck(spec).deck


def _app(deck) -> dict[str, str | None]:
    with zipfile.ZipFile(deck) as archive:
        root = etree.fromstring(archive.read("docProps/app.xml"))
    assert root.tag == f"{_EXTENDED}Properties"
    return {child.tag.removeprefix(_EXTENDED): child.text for child in root}


def test_the_files_title_is_the_decks_and_nobody_elses_name_is_on_it(tmp_path):
    core = Presentation(str(_build(tmp_path, "title: Quarterly review\n"))).core_properties
    assert core.title == "Quarterly review"
    assert core.last_modified_by == ""
    assert core.comments == ""


def test_every_word_a_template_says_of_itself_is_cleared(tmp_path):
    template = Presentation()
    fields = (
        "author",
        "last_modified_by",
        "comments",
        "subject",
        "keywords",
        "category",
        "content_status",
        "version",
    )
    for field in ("title", "language", *fields):
        setattr(template.core_properties, field, f"the template's {field}")
    template.core_properties.revision = 7
    template.save(str(tmp_path / "brand.pptx"))
    (tmp_path / "brand.theme.yaml").write_text("name: brand\ntemplate: brand.pptx\n")

    deck = _build(tmp_path, "title: Mine\n", theme=str(tmp_path / "brand.theme.yaml"))
    core = Presentation(str(deck)).core_properties
    assert {field: getattr(core, field) for field in fields} == dict.fromkeys(fields, "")
    assert core.title == "Mine"
    assert (core.language, core.revision) == ("the template's language", 7)
    assert core.identifier.startswith("deckwright:")


@pytest.mark.parametrize(
    ("head", "title"),
    [
        ("", ""),
        ("title: 2026\n", "2026"),
        (f"title: {'x' * 300}\n", "x" * 255),
        ('title: "a\\x0bb\\x07 \\ud800\\uffff😀"\n', "ab 😀"),
    ],
    ids=["no-title", "a-number", "longer-than-the-property-holds", "what-xml-cannot-hold"],
)
def test_the_files_title_where_the_deck_gives_no_ordinary_one(tmp_path, head, title):
    assert Presentation(str(_build(tmp_path, head))).core_properties.title == title


def test_the_file_counts_its_own_slides_and_lists_nothing_of_the_templates(tmp_path):
    deck = _build(tmp_path, "", "title: A\n---\ntitle: B\nnotes: Say this.\n---\ntitle: C\n")
    assert _app(deck) == {
        "Application": "deckwright",
        "Slides": "3",
        "Notes": "1",
        "HiddenSlides": "0",
    }


def test_a_template_with_no_extended_properties_gets_none(tmp_path):
    Presentation().save(str(tmp_path / "full.pptx"))
    prs = Presentation(str(tmp_path / "full.pptx"))
    for rel_id, rel in list(prs.part.package._rels.items()):
        if rel.reltype.endswith("/extended-properties"):
            prs.part.package._rels.pop(rel_id)
    prs.save(str(tmp_path / "bare.pptx"))
    with zipfile.ZipFile(tmp_path / "bare.pptx") as archive:
        assert "docProps/app.xml" not in archive.namelist()
    (tmp_path / "bare.theme.yaml").write_text("name: bare\ntemplate: bare.pptx\n")

    deck = _build(tmp_path, "title: T\n", theme=str(tmp_path / "bare.theme.yaml"))
    with zipfile.ZipFile(deck) as archive:
        assert "docProps/app.xml" not in archive.namelist()


def test_the_file_counts_the_slides_the_show_skips(tmp_path):
    slides = "title: A\n---\ntitle: B\nhide: true\n---\ntitle: C\nhide: true\n---\ntitle: D\n"
    assert _app(_build(tmp_path, "", slides))["HiddenSlides"] == "2"
