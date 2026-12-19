"""Drive every brand template you have through every capability.

The set is whatever `.pptx` files live in the theme directory — the same ones your decks
name with `theme:`. That makes this guard exactly as strong as the diversity of what is
there, which is a fact to read at runtime rather than a number to write down here.

`templates/` is gitignored, so this module skips where it is empty, and it never runs in
CI."""

from __future__ import annotations

import yaml

import pathlib

import pytest

from deckwright.conform import conform
from deckwright.qa.geometry import (
    check_bounds,
    check_contrast,
    check_placement_fit,
    check_reserved,
)
from deckwright.conform.sample import is_sample
from deckwright.qa.package import check_package
from deckwright.theme import load_theme
from tests.ooxml import PACKAGE_ROOTS, validate_deck

SAMPLES = pathlib.Path(__file__).resolve().parents[1] / "templates"
# The aspect is exactly what a fixed percentage stops fitting at, so a -4-3 file earns its
# own run rather than being folded into its 16:9 twin; a generated `deckwright sample` is
# refused by its own docProps mark, since it varies in nothing.
TEMPLATES = (
    sorted(p for p in SAMPLES.glob("*.pptx") if not is_sample(p)) if SAMPLES.is_dir() else []
)

#: Release gate. Unset, any number of templates is accepted; set, a thinner set fails
#: rather than passing quietly.
_MIN_ENV_VAR = "DECKWRIGHT_TEMPLATES_MIN"


def _required_templates() -> int:
    from pw_foundation.utils.env import resolve_int

    n: int = resolve_int(None, _MIN_ENV_VAR, default=0)
    return max(n, 0)


def test_the_template_set_is_as_large_as_this_run_requires():
    """Skipped along with the rest when there are no templates at all — the runbook says to
    run this on a machine holding them. What it catches is a set that is present but thin."""
    required = _required_templates()
    if not required:
        pytest.skip(f"{_MIN_ENV_VAR} unset — any number of templates is accepted")
    assert len(TEMPLATES) >= required, (
        f"{_MIN_ENV_VAR}={required} but {SAMPLES} holds {len(TEMPLATES)} usable "
        f"template(s): {[p.name for p in TEMPLATES]}. This is the primary guard; "
        f"a narrow set is a weaker release, not a smaller one."
    )


pytestmark = pytest.mark.skipif(not TEMPLATES, reason="no brand templates are present")


def _sidecar_for(template: pathlib.Path) -> pathlib.Path | None:
    """The adopted theme bound to this template, if it has one."""
    for path in sorted(SAMPLES.glob("*.theme.yaml")):
        declared = (yaml.safe_load(path.read_text()) or {}).get("template")
        if declared and pathlib.Path(declared).name == template.name:
            return path
    return None


# One xdist group per template: under `--dist loadgroup` its tests share a worker, so this
# module-scoped fixture builds each template once rather than once per worker it lands on.
@pytest.fixture(
    scope="module",
    params=[pytest.param(p.name, marks=pytest.mark.xdist_group(p.name)) for p in TEMPLATES],
)
def built(request, tmp_path_factory):
    """Every capability built against one template, once, through its adopted theme where
    it has one — that is the theme its decks resolve."""
    template = SAMPLES / request.param
    out = tmp_path_factory.mktemp("conform") / template.stem[:40]
    return conform(template, out, theme=_sidecar_for(template))


def _derived(built) -> dict:
    """The theme YAML `conform` wrote — what `derive` actually decided. Read as YAML, never through
    `load_theme`, which fills every unbound role from deckwright's own defaults."""
    import yaml

    return yaml.safe_load(pathlib.Path(built.theme).read_text())


def _scheme_of(built) -> dict[str, str]:
    """The template's own clrScheme, so a bound slot can be resolved to a colour."""
    from pptx import Presentation

    from deckwright.theme.clrscheme import parse_color_scheme, read_theme_xml

    # Through the theme's own pointer, which is how the loader reaches it — nothing
    # copies the binary any more, so a hardcoded layout here would be a second guess.
    theme_path = pathlib.Path(built.theme)
    declared = yaml.safe_load(theme_path.read_text())["template"]
    master = Presentation(str((theme_path.parent / declared).resolve())).slide_masters[0]
    return parse_color_scheme(read_theme_xml(master))


def _brand_accents_in_scheme(built) -> dict[str, str]:
    """Accent slots holding a colour Microsoft does not ship — what a bind could take."""
    return {
        slot: hex_
        for slot, hex_ in _scheme_of(built).items()
        if slot.startswith("accent") and hex_.upper() not in _MICROSOFT_ACCENTS
    }


def _bound_accents(built) -> dict[str, str]:
    """`{accent-N: hex}` for the accents the derived theme really bound."""
    bind = _derived(built).get("bind", {})
    scheme = _scheme_of(built)
    return {
        role: scheme[slot].upper()
        for role, slot in sorted(bind.items())
        if role.startswith("accent-") and slot in scheme
    }


@pytest.mark.parametrize(
    "name", [pytest.param(p.name, marks=pytest.mark.xdist_group(p.name)) for p in TEMPLATES]
)
def test_the_draft_extract_writes_from_the_template_builds(name, tmp_path):
    """`extract` promises a draft that builds, and a brand template is a deck nobody shaped
    for deckwright — where the draft's sizing guesses meet real copy."""
    from typer.testing import CliRunner

    from deckwright.cli import app
    from deckwright.compile import build_deck

    draft = tmp_path / "draft.deck.yaml"
    result = CliRunner().invoke(app, ["extract", str(SAMPLES / name), "-o", str(draft)])
    assert result.exit_code == 0, result.output
    assert build_deck(draft).deck.is_file()


def test_every_capability_builds_on_the_template(built):
    assert built.failed == [], f"{built.template}: {built.failed}"


def test_the_deck_it_produced_can_be_read_back(built):
    """Every exercise, through this template, reads back as the build that made it: a
    `diff` false positive on an untouched deck is a defect in the matching, not the deck."""
    from pptx import Presentation

    from deckwright.compile.readback import read_back

    assert built.deck is not None
    assert len(Presentation(str(built.deck)).slides) == len(built.passed)
    drift = read_back(built.deck)
    assert drift.edited is False
    assert drift.changes == (), f"{built.template}: {drift.changes[:5]}"


def test_powerpoint_would_open_what_the_build_saved(built):
    """Timing is the one tree written as raw XML, so an id it names is checked by nothing the
    manifest holds — PowerPoint repairs the file and drops the build."""
    broken = check_package(built.deck)
    assert broken == [], f"{built.template}: {[f.detail for f in broken]}"


def _source(built) -> pathlib.Path:
    """The template the build started from: a name in the theme directory, or a path."""
    return SAMPLES / built.template


def test_every_part_the_build_wrote_is_valid_ooxml(built):
    """No schema fault in the build is its own (`docs/testing.md`)."""
    report = validate_deck(built.deck)
    own, _ = report.split(validate_deck(_source(built)))
    assert own == {}, f"{built.template}: {own}"
    assert any(p.startswith("ppt/slides/") for p in report.valid)


def test_the_templates_own_parts_are_reported_apart(built):
    """A fault the template handed the build is an `xfail` naming the part and its first
    error, which `-rx` shows."""
    report = validate_deck(built.deck)
    checked = set(report.valid) | set(report.invalid)
    assert any(p.startswith("ppt/slideMasters/") for p in checked)
    assert any(p.startswith("ppt/theme/") for p in checked)
    _, inherited = report.split(validate_deck(_source(built)))
    if inherited:
        named = "; ".join(f"{p}: {e[0]}" for p, e in sorted(inherited.items()))
        pytest.xfail(f"{built.template}: {named}")


# Roots a template's build may carry that no vendored schema declares, beyond the package's
# own: SVG media, a template's customXml and document properties, and Microsoft parts.
_UNCHECKED_ROOTS = PACKAGE_ROOTS | {
    "{http://schemas.openxmlformats.org/officeDocument/2006/custom-properties}Properties",
    "{http://schemas.openxmlformats.org/officeDocument/2006/customXml}datastoreItem",
    "{http://schemas.microsoft.com/office/2006/metadata/contentType}contentTypeSchema",
    "{http://schemas.microsoft.com/office/2006/metadata/properties}properties",
    "{http://schemas.microsoft.com/sharepoint/v3/contenttype/forms}FormTemplates",
    "{http://schemas.microsoft.com/office/powerpoint/2015/10/main}revInfo",
    "{http://schemas.microsoft.com/office/drawing/2012/chartStyle}chartStyle",
    "{http://schemas.microsoft.com/office/drawing/2012/chartStyle}colorStyle",
    "{http://www.w3.org/2000/svg}svg",
}


def test_what_the_build_leaves_unjudged_is_known(built):
    """Every unchecked root is of a kind above and every passed-over namespace Microsoft's;
    anything else is content nobody has looked at."""
    report = validate_deck(built.deck)
    strange = sorted(set(report.unchecked.values()) - _UNCHECKED_ROOTS)
    assert strange == [], f"{built.template}: unchecked roots nobody has looked at: {strange}"
    foreign = sorted(
        ns
        for seen in report.passed_over.values()
        for ns in seen
        if not ns.startswith("http://schemas.microsoft.com/")
    )
    assert foreign == [], f"{built.template}: passed over and not Microsoft's: {foreign}"


def test_every_picture_and_chart_the_build_placed_says_what_it_shows(built):
    """Every exercise labels its figures, and the build marks its own backdrops decorative, so
    a finding is a picture site that dropped the label or left python-pptx's file name as one."""
    from deckwright.qa.alt import check_alt_text

    unlabelled = check_alt_text(built.deck)
    assert unlabelled == [], f"{built.template}: {[f.detail for f in unlabelled]}"


def test_every_link_and_jump_the_build_wrote_reaches_its_target(built):
    from deckwright.qa.links import check_links

    broken = check_links(built.deck)
    assert broken == [], f"{built.template}: {[f.detail for f in broken]}"


def test_no_text_is_unreadable_on_what_was_really_painted_behind_it(built):
    """Ink lost on its own background. Errors only: below the 3:1 floor is an error, and a
    warning is a brand accent a percent under AA rather than a defect."""
    import json

    from deckwright.qa.model import Severity

    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    theme = load_theme(built.theme)
    unreadable = [f for f in check_contrast(manifest, theme) if f.severity is Severity.ERROR]
    assert unreadable == [], f"{built.template}: {[f.detail for f in unreadable]}"


def test_a_template_that_paints_a_picture_has_its_pixels_read_not_its_page_role(built):
    """A photograph is not one colour, so a deck on one cannot record only one. Without this,
    dropping the inherited-backdrop path leaves the check comparing the palette against itself."""
    import json

    theme = load_theme(built.theme)
    if theme.surface is None or theme.surface.media is None:
        pytest.skip(f"{built.template} paints no picture behind its slides")
    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    # Only slides carrying no picture of their own: a placed photograph is sampled by a different
    # path, and its colours would keep this green with the inherited backdrop deleted.
    # `.get("shapes", [])` — a slide carrying only `notes:` has no shapes key at all.
    bare = [
        slide
        for slide in manifest["slides"]
        if slide.get("background") == "page"
        and not any(s.get("rendered") == "picture" for s in slide.get("shapes", []))
    ]
    assert bare, f"{built.template}: no slide composes on the template's own surface"
    papers = {
        str(shape["bg"]).upper()
        for slide in bare
        for shape in slide.get("shapes", [])
        if shape.get("bg")
    }
    # The samples are compared with each other, never with the palette: `derive` seeds `page` from
    # the same flattening of the same artwork, so the better the code agrees with itself the more
    # certainly every sample is also a declared role.
    assert len(papers) > 1, (
        f"{built.template}: every slide recorded the same background {papers} — the "
        f"master's picture was never sampled, only its page role read"
    )


def test_no_shape_the_build_drew_takes_the_templates_effects(built):
    """A theme's effect styles reach a shape only through its `p:style`; a reference left at
    python-pptx's default puts the template's shadow or bevel on the plate."""
    import re
    import zipfile

    from lxml import etree
    from pptx.oxml.ns import qn

    styled, kept = 0, []
    with zipfile.ZipFile(built.deck) as archive:
        for part in sorted(
            n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)
        ):
            for ref in etree.fromstring(archive.read(part)).iter(qn("a:effectRef")):
                name = ref.getparent().getparent().find(".//" + qn("p:cNvPr")).get("name")
                if not re.match(r"(s\d+|m)\.", name):
                    continue  # a slide the template brought with it
                styled += 1
                if ref.get("idx") != "0":
                    kept.append(f"{part}: {name}")
    assert styled, f"{built.template}: the build drew no shape carrying a style"
    assert kept == [], f"{built.template}: {kept}"


def test_nothing_lands_outside_the_slide(built):
    import json

    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    theme = load_theme(built.theme)
    assert check_bounds(manifest, theme) == []


def test_nothing_escapes_the_rect_it_was_placed_in(built):
    """`bounds` above only asks whether a shape is on the slide, so a component that
    overruns its own placement and lands on its neighbour passes it."""
    import json

    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    theme = load_theme(built.theme)
    assert check_placement_fit(manifest, theme) == []


def test_nothing_intrudes_on_a_region_the_brand_reserves(built):
    """Only meaningful for a template onboarded with a tuned sidecar: `derive` emits no `reserve:`,
    and `check_reserved` returns `[]` for a theme declaring none. Skipped rather than left green so
    the gap is visible; the check itself is covered in `tests/qa/test_geometry_bounds.py`."""
    import json

    theme = load_theme(built.theme)
    if not theme.reserve:
        pytest.skip(f"{built.template}: the derived theme declares no reserved region")
    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    assert check_reserved(manifest, theme) == []


def test_every_brand_accent_the_template_owns_is_bound(built):
    """Skipped for a template that never edited the Office palette: it has no brand to bind, which
    is a fact about that template, not a defect. Asserted against `derive`'s own `bind` —
    `Theme.palette.accents` is filled from deckwright's defaults when nothing was bound."""
    if not _brand_accents_in_scheme(built):
        pytest.skip(f"{built.template}: every accent slot holds a stock Office colour")
    assert _bound_accents(built), (
        f"{built.template} owns brand accents but bound none — the binding path stopped running"
    )


# Spelled out here rather than imported: a test that asks the code under test whether
# a colour is stock passes just as happily when that check is gutted.
_MICROSOFT_ACCENTS = frozenset(
    {
        "4F81BD",
        "C0504D",
        "9BBB59",
        "8064A2",
        "4BACC6",
        "F79646",  # Office 2007
        "4472C4",
        "ED7D31",
        "A5A5A5",
        "FFC000",
        "5B9BD5",
        "70AD47",  # Office 2013-2021
        "156082",
        "E97132",
        "196B24",
        "0F9ED5",
        "A02B93",
        "4EA72E",  # Office 2024
    }
)


def test_no_unedited_microsoft_accent_is_adopted_as_a_brand_colour(built):
    """Some templates ship stock accents they never use; adopting one is a lie. Over the
    colours actually bound, so an empty result means "nothing stock got in", never "nothing bound".
    """
    if not _brand_accents_in_scheme(built):
        pytest.skip(f"{built.template}: every accent slot holds a stock Office colour")
    accents = _bound_accents(built)
    assert accents, "nothing bound — the assertion below would hold over an empty set"
    adopted = sorted((role, hex_) for role, hex_ in accents.items() if hex_ in _MICROSOFT_ACCENTS)
    assert adopted == [], f"{built.template} adopted Microsoft's own colours: {adopted}"


# --- the title PowerPoint lists ----------------------------------------------------------


def _slides_of(built):
    """Each slide the build wrote: its manifest record beside its parsed part."""
    import json
    import zipfile

    from lxml import etree

    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    with zipfile.ZipFile(built.deck) as archive:
        return [
            (slide, etree.fromstring(archive.read(f"ppt/slides/slide{slide['index']}.xml")))
            for slide in manifest["slides"]
        ]


def test_every_built_slide_has_the_title_powerpoint_lists(built):
    """One title placeholder a slide, on the frame the build drew its title in."""
    from pptx.oxml.ns import qn

    titled, wrong = 0, []
    for slide, root in _slides_of(built):
        index = slide["index"]
        recorded = [
            s["text"]
            for s in slide.get("shapes", [])
            if s.get("name") == f"s{index}.chrome.title" and s.get("text")
        ]
        if not recorded:
            continue
        titled += 1
        marked = [
            sp
            for sp in root.iter(qn("p:sp"))
            if (ph := sp.find(f".//{qn('p:nvPr')}/{qn('p:ph')}")) is not None
            and ph.get("type") == "title"
        ]
        names = [sp.find(f".//{qn('p:cNvPr')}").get("name") for sp in marked]
        words = ["".join(t.text or "" for t in sp.iter(qn("a:t"))) for sp in marked]
        if names not in ([f"s{index}.chrome"], [f"s{index}.chrome.title"]):
            wrong.append(f"slide {index}: title placeholders {names}")
        elif recorded[0] not in words[0]:
            wrong.append(f"slide {index}: {words[0]!r} lacks {recorded[0]!r}")
    assert titled, f"{built.template}: no slide records a title"
    assert wrong == [], f"{built.template}: {wrong}"


# What a template's title may set that the frame need not answer: its own geometry, the
# paragraph's own level, a bullet's dress under `buNone`, and a fit under `spAutoFit`.
_MOOT = {
    "SHAPE": {"xfrm", "prstGeom"},
    "BODY": {"normAutofit", "noAutofit"},
    "PARAGRAPH": {"lvl", "buClr", "buSzPts", "buSzPct", "buFont"},
    "RUN": set(),
}


def _title_style_sets(template: pathlib.Path, layout_name: str) -> dict[str, set[str]]:
    """Every attribute and child the template gives a title, from its own XML: the title style
    of the composing master, and the title placeholders of that master and its layout."""
    from lxml import etree
    from pptx import Presentation
    from pptx.oxml.ns import qn

    def names(element) -> set[str]:
        if element is None:
            return set()
        children = {etree.QName(c).localname for c in element if isinstance(c.tag, str)}
        return set(element.attrib) | children - {"extLst"}

    out: dict[str, set[str]] = {"SHAPE": set(), "BODY": set(), "PARAGRAPH": set(), "RUN": set()}

    def level(element) -> None:
        out["PARAGRAPH"] |= names(element)
        if element is not None:
            out["RUN"] |= names(element.find(qn("a:defRPr")))

    for master in Presentation(str(template)).slide_masters:
        layouts = [layout for layout in master.slide_layouts if layout.name == layout_name]
        if not layouts:
            continue
        level(master._element.find(f".//{qn('p:titleStyle')}/{qn('a:lvl1pPr')}"))
        for part in (master, *layouts):
            for sp in part._element.iter(qn("p:sp")):
                ph = sp.find(f".//{qn('p:nvPr')}/{qn('p:ph')}")
                if ph is None or ph.get("type") not in ("title", "ctrTitle"):
                    continue
                out["SHAPE"] |= names(sp.find(qn("p:spPr")))
                out["BODY"] |= names(sp.find(f"{qn('p:txBody')}/{qn('a:bodyPr')}"))
                level(sp.find(f"{qn('p:txBody')}/{qn('a:lstStyle')}/{qn('a:lvl1pPr')}"))
    return out


def test_the_title_frame_takes_nothing_from_the_templates_title_style(built):
    """A title placeholder inherits whatever it leaves unsaid, so a property the template
    sets and the frame does not is a title that draws as the template's."""
    import json

    from deckwright.utils import title

    manifest = json.loads(built.deck.with_suffix(".manifest.json").read_text())
    supplied = _title_style_sets(_source(built), manifest["compose_layout"])
    assert supplied["RUN"], f"{built.template}: no title style found to compare with"
    unsaid = {
        where: sorted(names - getattr(title, where) - _MOOT[where])
        for where, names in supplied.items()
        if names - getattr(title, where) - _MOOT[where]
    }
    assert unsaid == {}, f"{built.template}: {unsaid}"


def _meet(a: dict, b: dict) -> bool:
    """Whether two recorded boxes share more than an edge, in inches."""
    across = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    down = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return across > 0.02 and down > 0.02


def test_the_title_is_read_before_what_it_does_not_touch(built):
    """Shapes are read in the order the file holds them. Chrome that lands on a placement
    stays over it; on every other slide it comes first. The slide's number is read last."""
    import re

    from pptx.oxml.ns import qn

    clear, touching, late = 0, 0, []
    for slide, root in _slides_of(built):
        index = slide["index"]
        own = re.compile(rf"s{index}\.chrome(\.(?!number\b)|$)")
        placement = re.compile(rf"(s{index}|m)\.(?!chrome|bg\b)")
        boxes = [s["box"] for s in slide.get("shapes", []) if own.match(s.get("name") or "")]
        placed = [p["box"] for p in slide.get("placements", [])]
        if not boxes or not placed:
            continue
        if any(_meet(box, other) for box in boxes for other in placed):
            touching += 1
            continue
        clear += 1
        tree = root.find(f".//{qn('p:spTree')}")
        names = [
            props.get("name") for child in tree[2:] for props in [child.find(f".//{qn('p:cNvPr')}")]
        ]
        chrome = [i for i, name in enumerate(names) if own.match(name)]
        body = [i for i, name in enumerate(names) if placement.match(name)]
        if body and max(chrome) > min(body):
            late.append(f"slide {index}: {names}")
    assert clear and touching, f"{built.template}: {clear} clear, {touching} touching"
    assert late == [], f"{built.template}: {late[:3]}"


def test_the_slide_number_is_read_last_on_every_slide(built):
    from pptx.oxml.ns import qn

    last = [
        root.find(f".//{qn('p:spTree')}")[-1].find(f".//{qn('p:cNvPr')}").get("name")
        for _, root in _slides_of(built)
    ]
    assert last == [f"s{n}.chrome.number" for n in range(1, len(last) + 1)], built.template


# --- what the file says of itself --------------------------------------------------------


def _listed_in_properties(deck) -> set[str]:
    """Every name a file's extended properties list: its slides, themes and fonts."""
    import zipfile

    from lxml import etree

    with zipfile.ZipFile(deck) as archive:
        if "docProps/app.xml" not in archive.namelist():
            return set()
        root = etree.fromstring(archive.read("docProps/app.xml"))
    return {(el.text or "").strip() for el in root.iter("{*}lpstr")} - {""}


def test_the_file_describes_the_deck_not_its_template(built):
    """The exercise deck has no `title:`, so a title here is one the template left."""
    import re
    import zipfile

    from lxml import etree
    from pptx import Presentation

    spec = built.deck.parent / ".build" / f"{built.deck.stem}.deck.yaml"
    titled = next(yaml.safe_load_all(spec.read_text())).get("title", "")
    core = Presentation(str(built.deck)).core_properties
    assert core.title == titled
    assert (core.author, core.last_modified_by, core.comments) == ("", "", "")
    with zipfile.ZipFile(built.deck) as archive:
        members = archive.namelist()
        app = etree.fromstring(archive.read("docProps/app.xml"))
    slides = [m for m in members if re.fullmatch(r"ppt/slides/slide\d+\.xml", m)]
    assert app.findtext("{*}Slides") == str(len(slides))
    kept = _listed_in_properties(built.deck) & _listed_in_properties(_source(built))
    assert kept == set(), f"{built.template}: {sorted(kept)}"


def test_no_built_slide_keeps_a_placeholder_nobody_filled(built):
    """A layout's placeholders are cloned onto each slide; the build fills none but its title."""
    from pptx.oxml.ns import qn

    left = [
        f"slide {slide['index']}: {ph.get('type')}"
        for slide, root in _slides_of(built)
        for ph in root.iter(qn("p:ph"))
        if ph.get("type") != "title"
    ]
    assert left == [], f"{built.template}: {left[:3]}"
