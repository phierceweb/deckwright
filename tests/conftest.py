"""Shared fixtures. Tests never touch the real brand template."""

from __future__ import annotations

import json
import pathlib
import textwrap

import pytest
from pptx import Presentation
from pptx.util import Inches

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.compile.manifest import ManifestRecorder
from deckwright.layouts.components import registered_components
from deckwright.layouts.place import content_rect
from deckwright.layouts.registry import SlideCtx
from deckwright.spec.model import Background, SlideSpec
from deckwright.theme import Grid, Scale
from deckwright.theme.chartstyle import ChartStyle
from deckwright.theme.defaults import DEFAULT_PAIRS
from deckwright.theme.model import Theme, TypeStyle
from deckwright.theme.palette import build_palette


LEGACY_GLYPHS = (
    "arrow-down",
    "arrow-left",
    "arrow-right",
    "arrow-up",
    "bell",
    "bolt",
    "calendar",
    "chart-bar",
    "chart-line",
    "chart-pie",
    "check",
    "circle",
    "clock",
    "close",
    "cloud",
    "diamond",
    "document",
    "download",
    "eye",
    "flag",
    "folder",
    "gear",
    "globe",
    "grid",
    "heart",
    "info",
    "layers",
    "lightbulb",
    "list",
    "lock",
    "mail",
    "minus",
    "pin",
    "plus",
    "ring",
    "search",
    "shield",
    "square",
    "star",
    "target",
    "triangle",
    "upload",
    "user",
    "users",
    "warning",
)
"""Glyph names decks in the wild are written against. Every one has to keep resolving.

They are the library's oldest public surface and the only names guaranteed to be
spelled deckwright's way rather than Material's, so they are what a rename or a
re-vendoring breaks first.
"""


@pytest.fixture
def legacy_glyphs() -> tuple[str, ...]:
    return LEGACY_GLYPHS


@pytest.fixture
def synthetic_template(tmp_path):
    """A 16:9 .pptx with the stock Office theme — stands in for a brand template."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    path = tmp_path / "synthetic.pptx"
    prs.save(str(path))
    return path


@pytest.fixture
def wide_template(tmp_path):
    """A 26.666x15in .pptx — exactly twice the standard canvas on both axes."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(26.666), Inches(15.0)
    path = tmp_path / "wide.pptx"
    prs.save(str(path))
    return path


@pytest.fixture(autouse=True)
def _isolated_registries():
    """Registrations made in a test never leak. ``_LOADED_EXTENSIONS`` is half of the same
    state — roll back only the registry and an extension reloads with its components gone."""
    from deckwright.layouts import components as components_mod
    from deckwright.layouts import registry as registry_mod

    saved, measures = dict(components_mod._REGISTRY), dict(components_mod._MEASURES)
    loaded = set(registry_mod._LOADED_EXTENSIONS)
    try:
        yield
    finally:
        components_mod._REGISTRY.clear()
        components_mod._REGISTRY.update(saved)
        components_mod._MEASURES.clear()
        components_mod._MEASURES.update(measures)
        registry_mod._LOADED_EXTENSIONS.clear()
        registry_mod._LOADED_EXTENSIONS.update(loaded)


@pytest.fixture(autouse=True)
def _file_only_extract(request, monkeypatch):
    """`extract` fills what the file cannot show from the spec a build kept, so a test of what
    the file alone gives back would pass on the spec's word. A test of that spec opts in."""
    if request.node.get_closest_marker("kept_spec") is None:
        monkeypatch.setattr("deckwright.spec._manifest.kept_placements", lambda *a, **k: {})


SCALE = Scale(13.333, 7.5)

RAMP = {
    "kicker": TypeStyle(14 / 7.5, SCALE, bold=True),
    "caption": TypeStyle(13 / 7.5, SCALE),
    "body": TypeStyle(11 / 7.5, SCALE),
    "lead": TypeStyle(19 / 7.5, SCALE),
    "head": TypeStyle(18 / 7.5, SCALE, bold=True),
    "stat": TypeStyle(36 / 7.5, SCALE, bold=True),
    "subtitle": TypeStyle(15 / 7.5, SCALE),
    "title": TypeStyle(32 / 7.5, SCALE, bold=True),
    "display": TypeStyle(46 / 7.5, SCALE, bold=True),
    "hero": TypeStyle(56 / 7.5, SCALE, bold=True),
}

CHART = ChartStyle()


FIXTURE_ROLES = {
    "page": "FFFFFF",
    "ink": "2D0937",
    "muted": "573C65",
    "line": "EDEDED",
    "surface": "F5F6F8",
    "surface-ink": "2D0937",
    "inverse": "2D0937",
    "inverse-ink": "FFFFFF",
    "accent-1": "27B94C",
    "accent-2": "18CEDA",
    "accent-3": "4DB6AC",
    "accent-4": "A78BD0",
}
PALETTE = build_palette(FIXTURE_ROLES, pairs=DEFAULT_PAIRS)


@pytest.fixture
def theme():
    return Theme(
        name="t",
        template=pathlib.Path("x.pptx"),
        drop_template_slides=False,
        palette=PALETTE,
        scale=SCALE,
        face="Calibri",
        mono="Consolas",
        ramp=RAMP,
        min_pt=10.5,
        grid=Grid(
            scale=SCALE,
            top_frac=0.30 / 7.5,
            right_frac=0.61 / 13.333,
            bottom_frac=0.5 / 7.5,
            left_frac=0.62 / 13.333,
            columns=12,
            rows=12,
            gutter_frac=0.18 / 13.333,
            body_top_frac=1.7 / 7.5,
        ),
        marks={},
        line_weight=2.25,
        chart=CHART,
    )


@pytest.fixture
def ctx_factory(theme):
    """A ctx positioned on one placement. ``content`` maps chrome fields and at most
    one component key."""
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    def make(
        content,
        *,
        section=None,
        sections=("One", "Two", "Three"),
        theme_override=None,
        animate=None,
        background="page",
        base=None,
    ):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        manifest = ManifestRecorder(deck="d", theme="t")
        manifest.begin_slide(1, background=background, section=section)
        name = next((k for k in content if k in registered_components()), None)
        spec = SlideSpec(
            index=1,
            section=section,
            animate=animate,
            background=Background(kind=background),
            title=content.get("title"),
            kicker=content.get("kicker"),
            subtitle=content.get("subtitle"),
        )
        live = theme_override or theme
        return SlideCtx(
            slide=slide,
            theme=live,
            spec=spec,
            manifest=manifest,
            sections=sections,
            component=name,
            body=(content.get(name) or {}) if name else {},
            rect=content_rect(grid=live.grid),
            # The deck spec's own directory. A real build always sets it, so a
            # path resolved against `media_roots` is untestable while it is None.
            base=base,
        )

    return make


_QA_THEME = """
    name: testtheme
    template: assets/t.pptx
    bind: {page: lt1, ink: dk1, inverse: dk1, line: lt2}
    type:
      min_pt: 10.5
      ramp:
        kicker: {pt: 14, bold: true}
        caption: {pt: 12}
        body: {pt: 13.5}
        lead: {pt: 19}
        head: {pt: 18, bold: true}
        stat: {pt: 30, bold: true}
        subtitle: {pt: 15}
        title: {pt: 32, bold: true}
        display: {pt: 46, bold: true}
        hero: {pt: 52, bold: true}
    scale:
      margin: {top: 4%, right: 4.5751%, bottom: 6.6667%, left: 4.6501%}
      columns: 12
      gutter: 1.35%
      body_top: 22.6667%
    reserve:
      - name: logo-wedge
        poly: [{x: 100%, y: 72.2667%}, {x: 100%, y: 100%}, {x: 82.5%, y: 100%}]
"""


@pytest.fixture
def theme_file(tmp_path, synthetic_template):
    """A loadable theme YAML with its template beside it."""
    (tmp_path / "assets").mkdir(exist_ok=True)
    (tmp_path / "assets" / "t.pptx").write_bytes(synthetic_template.read_bytes())
    path = tmp_path / "testtheme.yaml"
    path.write_text(textwrap.dedent(_QA_THEME))
    return path


def save_blank_deck(path):
    """A real, openable one-slide .pptx at ``path`` — QA's package check reads the saved file,
    so a zero-byte placeholder is a finding of its own."""
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])
    prs.save(str(path))
    return path


def save_titled_deck(path):
    """One slide, titled, so the manifest beside it decides what a QA run finds."""
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[5]).shapes.title.text = "A title"
    prs.save(str(path))
    return path


def _qa_deck(tmp_path, theme_file, *, box):
    deck = save_titled_deck(tmp_path / "d.pptx")
    manifest = tmp_path / "d.manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "deck": "d.pptx",
                "theme": "testtheme",
                "theme_path": str(theme_file),
                "slide_w": 13.333,
                "slide_h": 7.5,
                "slides": [
                    {
                        "index": 1,
                        "background": "page",
                        "animations": [],
                        "shapes": [
                            {
                                "shape_id": 2,
                                "name": "Box",
                                "box": dict(zip("xywh", box, strict=True)),
                                "text": "hello",
                                "lines": ["hello"],
                                "font_pt": 13.5,
                                "fg": "2D0937",
                                "bg": "FFFFFF",
                                "rendered": "native",
                            }
                        ],
                    }
                ],
            }
        )
    )
    return deck, manifest


@pytest.fixture
def clean_manifest_deck(tmp_path, theme_file):
    return _qa_deck(tmp_path, theme_file, box=[1.0, 1.0, 3.0, 1.0])


@pytest.fixture
def dirty_manifest_deck(tmp_path, theme_file):
    return _qa_deck(tmp_path, theme_file, box=[12.0, 1.0, 3.0, 1.0])


def _slide_field(key, value):
    def spoil(data):
        data["slides"][0][key] = value
        return json.dumps(data)

    return spoil


def _slide_index(value):
    return _slide_field("index", value)


@pytest.fixture(
    params=[
        lambda data: "not json",
        lambda data: "[1]",
        lambda data: "[" * 100_000,
        _slide_index(float("inf")),
        _slide_index(float("nan")),
        _slide_index("1"),
        _slide_index(True),
        _slide_index(0),
        lambda data: json.dumps({**data, "slides": None}),
        lambda data: json.dumps({**data, "slides": {}}),
        lambda data: json.dumps({**data, "slides": [1]}),
        lambda data: json.dumps({**data, "slides": [*data["slides"], dict(data["slides"][0])]}),
    ],
    ids=[
        "not-json",
        "a-list",
        "nested-past-the-stack",
        "index-inf",
        "index-nan",
        "index-str",
        "index-true",
        "index-zero",
        "slides-null",
        "slides-an-object",
        "slides-not-records",
        "index-repeated",
    ],
)
def spoil_manifest(request):
    """Rewrites the manifest at a path into one no build writes."""

    def spoil(path: pathlib.Path) -> None:
        path.write_text(request.param(json.loads(path.read_text(encoding="utf-8"))))

    return spoil


_RECORD_LISTS = ("shapes", "placements", "animations")
_NOT_RECORDS = {"a-string": "x", "not-records": [1], "a-number": 5}


@pytest.fixture(
    params=[_slide_field(key, bad) for key in _RECORD_LISTS for bad in _NOT_RECORDS.values()],
    ids=[f"{key}-{what}" for key in _RECORD_LISTS for what in _NOT_RECORDS],
)
def spoil_records(request):
    """Rewrites the manifest at a path so one of its first slide's record lists is not one;
    `extract` reads past these, `qa` and `diff` refuse them."""

    def spoil(path: pathlib.Path) -> None:
        path.write_text(request.param(json.loads(path.read_text(encoding="utf-8"))))

    return spoil


def _record_field(key, field, value):
    def spoil(data):
        records = data["slides"][0].setdefault(key, [])
        if not records:
            records.append({})
        records[0][field] = value
        return json.dumps(data)

    return spoil


def _box_field(coordinate, value):
    def spoil(data):
        data["slides"][0]["shapes"][0]["box"][coordinate] = value
        return json.dumps(data)

    return spoil


# What each case spoils: the field a refusal names, and the manifest rewritten.
_WRONG_VALUES = {
    "deck_hash-a-number": ("deck_hash", lambda data: json.dumps({**data, "deck_hash": 5})),
    "theme_path-a-number": ("theme_path", lambda data: json.dumps({**data, "theme_path": 5})),
    "canvas-a-string": ("canvas", lambda data: json.dumps({**data, "canvas": "wide"})),
    "canvas-width-a-string": (
        "canvas",
        lambda data: json.dumps({**data, "canvas": {"w": "wide", "h": 7.5}}),
    ),
    "notes-a-number": ("notes", _slide_field("notes", 5)),
    "name-a-number": ("name", _record_field("shapes", "name", 5)),
    "shape_id-a-string": ("shape_id", _record_field("shapes", "shape_id", "2")),
    "box-coordinate-a-string": ("box", _box_field("x", "1.0")),
    "box-coordinate-nan": ("box", _box_field("y", float("nan"))),
    "box-a-string": ("box", _record_field("shapes", "box", "1,1,3,1")),
    "lines-a-number": ("lines", _record_field("shapes", "lines", 5)),
    "lines-of-numbers": ("lines", _record_field("shapes", "lines", [5])),
    "font_pt-a-string": ("font_pt", _record_field("shapes", "font_pt", "x")),
    "line_pt-a-number": ("line_pt", _record_field("shapes", "line_pt", 5)),
    "space_after_pt-a-number": (
        "space_after_pt",
        _record_field("shapes", "space_after_pt", 5),
    ),
    "line_advance-a-number": ("line_advance", _record_field("shapes", "line_advance", 1.02)),
    "fg-not-a-colour": ("fg", _record_field("shapes", "fg", "zzz")),
    "bg-of-three-digits": ("bg", _record_field("shapes", "bg", "FFF")),
    "glow-of-three-digits": ("glow", _record_field("shapes", "glow", "FFF")),
    "fill-empty": ("fill", _record_field("shapes", "fill", "")),
    "ground-of-seven-digits": ("ground", _record_field("shapes", "ground", "2D09370")),
    "fills-of-text": ("fills", _record_field("shapes", "fills", ["27B94C"])),
    "fills-colour-of-three-digits": (
        "fills",
        _record_field("shapes", "fills", [{"series": "North", "colour": "FFF"}]),
    ),
    "fills-role-a-number": (
        "fills",
        _record_field("shapes", "fills", [{"series": "North", "colour": "FFFFFF", "role": 1}]),
    ),
    "emphasis-not-a-colour": ("emphasis", _record_field("shapes", "emphasis", "blue")),
    "typed-a-number": ("typed", _record_field("shapes", "typed", 5)),
    "typed-of-numbers": ("typed", _record_field("shapes", "typed", [5])),
    "unseen-a-string": ("unseen", _record_field("shapes", "unseen", "so")),
    "plate-a-string": ("plate", _record_field("shapes", "plate", "no")),
    "placement-box-a-number": ("box", _record_field("placements", "box", 5)),
    "clicks-a-string": ("clicks", _record_field("animations", "clicks", "x")),
    "steps-a-number": ("steps", _record_field("animations", "steps", 5)),
    "steps-of-numbers": ("steps", _record_field("animations", "steps", [5])),
}


@pytest.fixture(params=list(_WRONG_VALUES), ids=list(_WRONG_VALUES))
def spoil_values(request):
    """Rewrites the manifest at a path so one field holds a value of a type no build writes;
    ``case`` is which, ``field`` the field a refusal names."""
    field, rewrite = _WRONG_VALUES[request.param]

    def spoil(path: pathlib.Path) -> None:
        path.write_text(rewrite(json.loads(path.read_text(encoding="utf-8"))))

    spoil.case, spoil.field = request.param, field
    return spoil


#: A checkout has bin/, CLAUDE.md and the gitignored content directories; an sdist
#: ships the package, the suite, the docs and the examples and nothing else. Tests
#: that assert on the *repository's* layout have nothing to check in the second case.
IS_CHECKOUT = (pathlib.Path(__file__).resolve().parents[1] / "bin").is_dir()


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "repo: asserts on the repository layout; skipped outside a checkout"
    )


def pytest_collection_modifyitems(config, items):
    if IS_CHECKOUT:
        return
    skip = pytest.mark.skip(reason="not a checkout — running from an sdist")
    for item in items:
        if "repo" in item.keywords:
            item.add_marker(skip)
