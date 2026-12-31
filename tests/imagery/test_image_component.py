"""What the ``image`` component refuses, and the geometry a mask forces on it: a build reaches
the squaring but never reads it back, and a circle drawn on an oblong is an oval."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from pptx.util import Inches

import deckwright.components  # noqa: F401 — registers the built-in components
from deckwright.errors import LayoutError, ThemeError
from deckwright.layouts.components import get_component


def _draw(ctx):
    get_component("image")(ctx)
    return list(ctx.slide.shapes)


def test_a_circle_mask_squares_the_placement(ctx_factory, white_wide):
    """A 16:9 placement masked to an ellipse would draw an oval, so the box is squared."""
    ctx = ctx_factory({"image": {"src": str(white_wide), "mask": "circle"}})
    picture = _draw(ctx)[0]
    assert picture.width == picture.height


def test_an_unmasked_picture_keeps_the_whole_placement(ctx_factory, white_wide):
    """The contrast with the test above: nothing else squares a placement."""
    ctx = ctx_factory({"image": {"src": str(white_wide)}})
    picture = _draw(ctx)[0]
    assert picture.width > picture.height


def test_a_circle_mask_refuses_a_contain_fit(ctx_factory, white_wide):
    """``contain`` re-oblongs the squared box to the source's aspect — an oval again."""
    ctx = ctx_factory({"image": {"src": str(white_wide), "mask": "circle", "fit": "contain"}})
    with pytest.raises(LayoutError, match="circle mask needs 'fit: cover'"):
        _draw(ctx)


def test_a_rounded_mask_accepts_a_contain_fit(ctx_factory, black_tall):
    """The refusal is specific to circles: a rounded rectangle of any aspect is fine."""
    ctx = ctx_factory({"image": {"src": str(black_tall), "mask": "rounded", "fit": "contain"}})
    assert _draw(ctx)


def test_a_radius_beyond_a_half_is_refused(ctx_factory, white_wide):
    ctx = ctx_factory({"image": {"src": str(white_wide), "mask": "rounded", "radius": 0.75}})
    with pytest.raises(LayoutError, match="fraction of the picture's short side"):
        _draw(ctx)


def test_a_missing_src_is_refused(ctx_factory):
    with pytest.raises(LayoutError, match="'src' must name an image file"):
        _draw(ctx_factory({"image": {"mask": "circle"}}))


def test_an_unknown_field_names_the_known_ones(ctx_factory, white_wide):
    ctx = ctx_factory({"image": {"src": str(white_wide), "opacity": 0.5}})
    with pytest.raises(LayoutError, match="unknown field 'opacity'"):
        _draw(ctx)


def test_an_over_line_without_text_is_refused(ctx_factory, white_wide):
    ctx = ctx_factory({"image": {"src": str(white_wide), "over": [{"rung": "title"}]}})
    with pytest.raises(LayoutError, match="every 'over' line needs a 'text'"):
        _draw(ctx)


def test_an_over_line_with_an_unknown_key_names_the_known_ones(ctx_factory, white_wide):
    ctx = ctx_factory(
        {"image": {"src": str(white_wide), "over": [{"text": "Hi", "colour": "red"}]}}
    )
    with pytest.raises(LayoutError, match="has no key 'colour'"):
        _draw(ctx)


def test_a_crop_that_is_not_an_aspect_is_refused(ctx_factory, white_wide):
    ctx = ctx_factory({"image": {"src": str(white_wide), "crop": "widescreen"}})
    with pytest.raises(LayoutError, match="write it as '16:9'"):
        _draw(ctx)


def test_an_inset_wider_than_the_picture_is_refused(ctx_factory, white_wide):
    """Silently clamping would stack the text outside the picture it belongs to."""
    ctx = ctx_factory({"image": {"src": str(white_wide), "inset": 0.9, "over": [{"text": "Hi"}]}})
    with pytest.raises(LayoutError, match="leaves the text no width"):
        _draw(ctx)


def test_what_is_behind_a_scrimmed_picture_is_the_picture_under_its_scrim(ctx_factory, white_wide):
    """Text laid over the picture reads against the scrim covering it, not its bare pixels."""
    from deckwright.utils.color import relative_luminance

    ctx = ctx_factory(
        {"image": {"src": str(white_wide), "scrim": {"pair": "inverse", "opacity": 0.9}}}
    )
    _draw(ctx)
    ground = ctx.behind(ctx.body_rect, ink="FFFFFF")
    assert relative_luminance(ground) < 0.2


def test_a_picture_carries_the_alt_it_was_given_and_never_its_file_name(ctx_factory, white_wide):
    """python-pptx writes the file name as `descr`; a screen reader would read it aloud."""
    described = _draw(ctx_factory({"image": {"src": str(white_wide), "alt": "A white sheet"}}))[0]
    bare = _draw(ctx_factory({"image": {"src": str(white_wide)}}))[0]
    assert described._element.nvPicPr.cNvPr.get("descr") == "A white sheet"
    assert bare._element.nvPicPr.cNvPr.get("descr") is None


def test_a_background_image_is_marked_decorative(theme, white_wide):
    """The backdrop has no component to take `alt:`, and is what the slide sits on."""
    from pptx import Presentation

    from deckwright.compile.manifest import ManifestRecorder
    from deckwright.imagery.paint import paint_backdrop
    from deckwright.layouts.registry import SlideCtx
    from deckwright.spec.model import Background, SlideSpec
    from deckwright.utils.a11y import described

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    spec = SlideSpec(index=1, background=Background(kind="image", image=str(white_wide)))
    manifest = ManifestRecorder(deck="d", theme="t")
    manifest.begin_slide(1, background=spec.background.pair)
    ctx = SlideCtx(
        slide=prs.slides.add_slide(prs.slide_layouts[6]), theme=theme, spec=spec, manifest=manifest
    )
    paint_backdrop(ctx)
    picture = next(s for s in ctx.slide.shapes if s.shape_type == 13)
    assert described(picture) == (None, True)


def test_an_animated_gif_goes_into_the_deck_as_it_is(tmp_path):
    """Cropped and masked, every frame of it: neither redraws the file."""
    import zipfile

    from deckwright.compile import build_deck

    frames = [Image.new("RGB", (64, 36), colour) for colour in ("black", "white", "red")]
    frames[0].save(tmp_path / "three.gif", save_all=True, append_images=frames[1:], duration=200)
    spec = tmp_path / "gif.deck.yaml"
    spec.write_text(
        "theme: base\ntitle: G\nout: G.pptx\n---\ntitle: T\nplace:\n  - at: {cols: full}\n"
        '    image: {src: three.gif, alt: Three frames, crop: "1:1", mask: circle}\n'
    )
    with zipfile.ZipFile(build_deck(spec).deck) as deck:
        media = [deck.read(name) for name in deck.namelist() if name.startswith("ppt/media/")]
    assert media == [(tmp_path / "three.gif").read_bytes()]


def test_a_focus_moves_the_part_of_the_picture_that_shows(ctx_factory, black_tall):
    """A 1:2 picture in a square shows its middle half, or the half round the point named."""
    for focus, cut in (({}, (0.25, 0.25)), ({"focus": [0.5, 0.3]}, (0.05, 0.45))):
        ctx = ctx_factory({"image": {"src": str(black_tall), "mask": "circle", **focus}})
        picture = _draw(ctx)[0]
        assert (picture.crop_top, picture.crop_bottom) == pytest.approx(cut)


@pytest.mark.parametrize(
    "focus",
    [0.5, [0.5], [0.5, 0.5, 0.5], ["50%", 0.5], [0.5, 1.2], [-0.1, 0.5], [True, 0.5]]
    + [[0.5, float("nan")], {"x": 0.5, "y": 0.5}],
    ids=str,
)
def test_a_focus_that_is_not_a_point_of_the_picture_is_refused(ctx_factory, black_tall, focus):
    ctx = ctx_factory({"image": {"src": str(black_tall), "focus": focus}})
    with pytest.raises(LayoutError, match="two numbers from 0 to 1, across then down"):
        _draw(ctx)


def test_a_focus_where_nothing_is_cut_is_refused(ctx_factory, black_tall):
    image = {"src": str(black_tall), "fit": "contain", "focus": [0.5, 0.3]}
    with pytest.raises(LayoutError, match="'fit: contain' with no 'crop' cuts nothing"):
        _draw(ctx_factory({"image": image}))
    assert _draw(ctx_factory({"image": {**image, "crop": "1:1"}}))


@pytest.fixture
def cached(tmp_path, monkeypatch):
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))


@pytest.mark.parametrize(
    "tone",
    [
        ["ink", "page"],
        {"dark": "ink", "light": "page"},
        {"dark": "ink", "light": "page", "filter": "red"},
    ],
    ids=["pair", "mapping", "filter"],
)
def test_a_tone_places_a_copy_in_two_of_the_themes_colours(ctx_factory, split_wide, cached, tone):
    picture = _draw(ctx_factory({"image": {"src": str(split_wide), "tone": tone}}))[0]
    shown = Image.open(io.BytesIO(picture.image.blob)).convert("RGB")
    assert (shown.getpixel((160, 10)), shown.getpixel((160, 170))) == (
        (0xFF, 0xFF, 0xFF),
        (0x2D, 0x09, 0x37),
    )


def test_a_tones_filter_reaches_the_copy(ctx_factory, tmp_path, cached):
    """Blue is dark to the eye and light through a blue filter."""
    half = Image.new("RGB", (200, 100), (0, 0, 255))
    half.paste((255, 255, 0), (0, 0, 100, 100))
    half.save(tmp_path / "half.png")
    tone = {"dark": "ink", "light": "page", "filter": "blue"}
    picture = _draw(ctx_factory({"image": {"src": str(tmp_path / "half.png"), "tone": tone}}))[0]
    shown = Image.open(io.BytesIO(picture.image.blob)).convert("RGB")
    assert shown.getpixel((150, 50)) == (0xFF, 0xFF, 0xFF)


def test_text_over_a_toned_picture_is_judged_on_the_colours_it_shows(
    ctx_factory, white_wide, cached
):
    """White as found and dark once toned, so white type needs no scrim over it."""
    image = {"src": str(white_wide), "over": [{"text": "Hi"}]}
    ctx = ctx_factory({"image": {**image, "tone": ["page", "inverse"]}})
    assert len(_draw(ctx)) == 2, "expected picture, textbox"
    assert ctx.behind(ctx.body_rect, ink="FFFFFF") == "2D0937"


@pytest.mark.parametrize(
    ("tone", "said"),
    [
        ("ink", "'tone' is two colour roles"),
        (["ink"], "'tone' is two colour roles"),
        (["ink", 3], "'tone' is two colour roles"),
        ({"dark": "ink"}, "'tone' is two colour roles"),
        ({"dark": "ink", "light": "page", "through": "red"}, "'tone' has no key 'through'"),
        ({"dark": "ink", "light": "page", "filter": "cyan"}, "one of red, green, blue, got 'cyan'"),
    ],
    ids=str,
)
def test_a_tone_that_is_not_two_roles_and_a_filter_is_refused(ctx_factory, white_wide, tone, said):
    with pytest.raises(LayoutError, match=said):
        _draw(ctx_factory({"image": {"src": str(white_wide), "tone": tone}}))


def test_a_tone_in_a_colour_the_theme_has_no_role_for_is_refused(ctx_factory, white_wide):
    with pytest.raises(ThemeError, match="no colour role 'teal'"):
        _draw(ctx_factory({"image": {"src": str(white_wide), "tone": ["teal", "page"]}}))
