"""What a slide's title frame says for itself once it is the slide's title placeholder."""

from __future__ import annotations

import textwrap

import pytest
from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn

from deckwright.compile import build_deck
from deckwright.utils.title import mark_title

_STATED_ATTRIBUTES = {
    "a:bodyPr": {
        "rot": "0",
        "spcFirstLastPara": "0",
        "vert": "horz",
        "wrap": "square",
        "lIns": "0",
        "tIns": "0",
        "rIns": "0",
        "bIns": "0",
        "rtlCol": "0",
        "anchor": "t",
        "anchorCtr": "0",
    },
    "a:lstStyle/a:lvl1pPr": {
        "marL": "0",
        "marR": "0",
        "indent": "0",
        "algn": "l",
        "defTabSz": "457200",
        "rtl": "0",
        "eaLnBrk": "1",
        "fontAlgn": "auto",
        "latinLnBrk": "0",
        "hangingPunct": "1",
    },
    "a:lstStyle/a:lvl1pPr/a:defRPr": {
        "sz": "1800",
        "b": "0",
        "i": "0",
        "u": "none",
        "strike": "noStrike",
        "kern": "1200",
        "cap": "none",
        "spc": "0",
        "baseline": "0",
    },
}


def _deck(tmp_path, slide: str, *, theme: str = "base", head: str = ""):
    spec = tmp_path / "t.deck.yaml"
    spec.write_text(f"theme: {theme}\ntitle: T\nout: out/T.pptx\n{head}---\n{slide}")
    return Presentation(str(build_deck(spec).deck))


def _title(tmp_path, slide: str, **how):
    return _deck(tmp_path, slide, **how).slides[0].shapes.title


def _tags(element) -> list[str]:
    return [etree.QName(child).localname for child in element]


def assert_states_every_property(shape) -> None:
    """Every value a title style could supply, read off the frame's own XML."""
    sp = shape._element
    assert sp.find(f".//{qn('p:nvPr')}")[0].tag == qn("p:ph")
    assert sp.find(f".//{qn('p:ph')}").attrib == {"type": "title"}
    assert sp.find(f".//{qn('p:cNvSpPr')}").get("txBox") is None
    drawn = sp.find(qn("p:spPr"))
    assert _tags(drawn) == ["xfrm", "prstGeom", "noFill", "ln", "effectLst"]
    assert _tags(drawn.find(qn("a:ln"))) == ["noFill"]
    assert len(drawn.find(qn("a:effectLst"))) == 0
    body = sp.find(qn("p:txBody"))
    for path, stated in _STATED_ATTRIBUTES.items():
        element = body.find("/".join(qn(step) for step in path.split("/")))
        assert {name: element.get(name) for name in stated} == stated, path
    assert _tags(body.find(qn("a:bodyPr"))) == ["spAutoFit"]
    level = body.find(f"{qn('a:lstStyle')}/{qn('a:lvl1pPr')}")
    assert _tags(level) == ["lnSpc", "spcBef", "spcAft", "buNone", "defRPr"]
    assert level.find(f"{qn('a:lnSpc')}/{qn('a:spcPct')}").get("val") == "100000"
    assert level.find(f"{qn('a:spcBef')}/{qn('a:spcPts')}").get("val") == "0"
    assert level.find(f"{qn('a:spcAft')}/{qn('a:spcPts')}").get("val") == "0"
    run = level.find(qn("a:defRPr"))
    assert _tags(run) == ["solidFill", "effectLst", "latin", "ea", "cs", "sym"]
    assert run.find(f"{qn('a:solidFill')}/{qn('a:schemeClr')}").get("val") == "tx1"
    faces = {tag: run.find(qn(f"a:{tag}")).get("typeface") for tag in ("latin", "ea", "cs", "sym")}
    assert faces == {"latin": "+mn-lt", "ea": "+mn-ea", "cs": "+mn-cs", "sym": "+mn-lt"}


def test_a_lone_title_is_the_slides_title_and_says_everything_a_title_style_could(tmp_path):
    title = _title(tmp_path, "title: Revenue is up\n")
    assert title.name == "s1.chrome.title"
    assert title.text_frame.text == "Revenue is up"
    assert_states_every_property(title)


def test_every_title_is_set_from_the_default_text_style_which_the_file_keeps(tmp_path):
    prs = _deck(tmp_path, "title: One\n---\ntitle: Two\n")
    for slide in prs.slides:
        assert_states_every_property(slide.shapes.title)
    styles = prs.part._element.find(qn("p:defaultTextStyle"))
    assert styles.find(qn("a:lvl1pPr")).get("defTabSz") == "457200"


def test_a_presentation_with_no_default_text_style_gets_the_schemas_values():
    """The `457200` tab and `1200` kern above are the default text style's; these are not."""
    prs = Presentation()
    styles = prs.part._element.find(qn("p:defaultTextStyle"))
    styles.getparent().remove(styles)
    shape = prs.slides.add_slide(prs.slide_layouts[6]).shapes.add_textbox(0, 0, 9, 9)
    mark_title(shape)
    level = shape._element.find(f".//{qn('a:lvl1pPr')}")
    assert level.get("defTabSz") == "914400"
    assert level.find(qn("a:defRPr")).get("kern") == "0"


def test_a_stacked_frame_is_the_title_with_its_lines_in_the_order_they_are_read(tmp_path):
    title = _title(tmp_path, "kicker: PART ONE\ntitle: Revenue is up\nsubtitle: And costs\n")
    assert title.name == "s1.chrome"
    assert [p.text for p in title.text_frame.paragraphs] == [
        "PART ONE",
        "Revenue is up",
        "And costs",
    ]


def test_a_slide_with_no_title_line_has_no_placeholder(tmp_path):
    shapes = _deck(tmp_path, "kicker: PART ONE\n").slides[0].shapes
    assert [s.name for s in shapes] == ["s1.chrome.kicker"]
    assert [s.name for s in shapes if s.is_placeholder] == []


def test_a_title_in_a_box_of_its_own_keeps_its_box_and_its_anchor(tmp_path):
    title = _title(
        tmp_path,
        "kicker: K\ntitle: T\nchrome:\n"
        "  title: {at: {box: {x: 10%, y: 50%, w: 40%, h: 20%}}, anchor: bottom}\n",
    )
    assert title.name == "s1.chrome.title"
    assert title._element.find(f".//{qn('a:bodyPr')}").get("anchor") == "b"
    box = [round(v / 914400, 2) for v in (title.left, title.top, title.width, title.height)]
    assert box == [1.33, 3.75, 5.33, 1.5]


def test_a_title_holding_a_link_is_one_title_and_the_link_still_resolves(tmp_path):
    title = _title(tmp_path, 'title: "See [the report](https://example.com/r)"\n')
    assert title.text_frame.text == "See the report"
    linked = [
        (run.text, run.hyperlink.address)
        for run in title.text_frame.paragraphs[0].runs
        if run.hyperlink.address
    ]
    assert linked == [("the report", "https://example.com/r")]


def test_a_japanese_title_keeps_the_face_the_theme_names_for_it(tmp_path):
    (tmp_path / "cjk.theme.yaml").write_text(
        textwrap.dedent("""\
            name: cjk
            type:
              ea: {ja: Hiragino Sans}
        """)
    )
    title = _title(tmp_path, "title: 売上は伸びました\n", theme=str(tmp_path / "cjk.theme.yaml"))
    properties = title.text_frame.paragraphs[0].runs[0]._r.rPr
    assert properties.get("lang") == "ja-JP"
    assert properties.find(qn("a:ea")).get("typeface") == "Hiragino Sans"


@pytest.mark.parametrize("slide", ["title: T\n", "kicker: K\ntitle: T\nsubtitle: S\n"])
def test_marking_a_marked_frame_changes_nothing(tmp_path, slide):
    title = _title(tmp_path, slide)
    before = etree.tostring(title._element)
    mark_title(title)
    assert etree.tostring(title._element) == before
