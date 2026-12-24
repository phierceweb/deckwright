import types

import pytest
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn

from deckwright.errors import ThemeError
from deckwright.theme.clrscheme import (
    parse_color_scheme,
    parse_font_scheme,
    read_theme_xml,
    solid_colour,
    theme_colours,
)

_A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _theme_xml(*, colors: str, fonts: str = "") -> bytes:
    fonts = fonts or (
        '<a:majorFont><a:latin typeface="Georgia"/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Verdana"/></a:minorFont>'
    )
    return (
        f'<a:theme xmlns:a="{_A}" name="T"><a:themeElements>'
        f'<a:clrScheme name="S">{colors}</a:clrScheme>'
        f'<a:fontScheme name="F">{fonts}</a:fontScheme>'
        f"</a:themeElements></a:theme>"
    ).encode()


def test_reads_srgb_slots():
    xml = _theme_xml(colors='<a:accent1><a:srgbClr val="27b94c"/></a:accent1>')
    assert parse_color_scheme(xml) == {"accent1": "27B94C"}


def test_reads_sysclr_slots_via_lastclr():
    xml = _theme_xml(colors='<a:dk1><a:sysClr val="windowText" lastClr="000000"/></a:dk1>')
    assert parse_color_scheme(xml) == {"dk1": "000000"}


def test_missing_clrscheme_raises_theme_error():
    xml = f'<a:theme xmlns:a="{_A}" name="T"><a:themeElements/></a:theme>'.encode()
    with pytest.raises(ThemeError, match="no clrScheme"):
        parse_color_scheme(xml)


def test_reads_font_scheme():
    assert parse_font_scheme(_theme_xml(colors="")) == ("Georgia", "Verdana")


def test_a_font_scheme_without_a_usable_latin_typeface_is_rejected():
    """Both halves of the guard: the element absent, and present but empty. Without it
    the deck is set in an empty face name, or the parse dies on an AttributeError."""
    absent = _theme_xml(
        colors="",
        fonts='<a:majorFont/><a:minorFont><a:latin typeface="Verdana"/></a:minorFont>',
    )
    with pytest.raises(ThemeError, match="no major latin typeface"):
        parse_font_scheme(absent)

    blank = _theme_xml(
        colors="",
        fonts=(
            '<a:majorFont><a:latin typeface="Georgia"/></a:majorFont>'
            '<a:minorFont><a:latin typeface=""/></a:minorFont>'
        ),
    )
    with pytest.raises(ThemeError, match="no minor latin typeface"):
        parse_font_scheme(blank)


def test_the_scheme_is_read_from_the_master_it_is_handed(synthetic_template):
    prs = Presentation(str(synthetic_template))
    scheme = parse_color_scheme(read_theme_xml(prs.slide_masters[0]))
    # The stock Office theme defines all twelve slots.
    assert {"dk1", "lt1", "dk2", "lt2", "hlink", "folHlink"} <= set(scheme)
    assert all(len(v) == 6 for v in scheme.values())


def test_a_theme_colour_is_found_through_the_masters_own_map(synthetic_template):
    """``bg1`` is the slot the map gives it, ``dk1`` the slot itself. A slot written in a notation
    the scheme is not read in has no hex, by either name."""
    master = Presentation(str(synthetic_template)).slide_masters[0]
    for name, slot in (("bg1", "dk1"), ("tx1", "lt1"), ("accent3", "accent4")):
        master._element.find(qn("p:clrMap")).set(name, slot)
    theme = master.part.part_related_by(RT.THEME)
    preset = b'<a:accent2><a:prstClr val="red"/></a:accent2>'
    before = b'<a:accent2><a:srgbClr val="C0504D"/></a:accent2>'
    assert before in theme.blob
    theme._blob = theme.blob.replace(before, preset)
    colours = theme_colours(master)
    assert {name: colours[name] for name in ("bg1", "tx1", "dk1", "lt1", "accent1", "accent3")} == {
        "bg1": "000000",
        "tx1": "FFFFFF",
        "dk1": "000000",
        "lt1": "FFFFFF",
        "accent1": "4F81BD",
        "accent3": "8064A2",
    }
    assert "accent2" not in colours


@pytest.mark.parametrize(
    ("change", "painted", "under"),
    [
        ("lumMod", "254061", "254061"),
        ("shade", "20344C", "20344C"),
        ("tint", "B9CDE5", "B9CDE5"),
        ("alpha", None, "4F81BD"),
        ("sat", None, None),
    ],
)
def test_a_lighter_or_darker_colour_is_worked_out_and_any_other_change_is_not_read(
    change, painted, under
):
    """The colour under an opacity is read only where it is asked for."""
    value = 50000 if change == "lumMod" else 40000
    colour = f'<a:schemeClr val="accent1"><a:{change} val="{value}"/></a:schemeClr>'
    cell = parse_xml(f"<a:tcPr {nsdecls('a')}><a:solidFill>{colour}</a:solidFill></a:tcPr>")
    assert solid_colour(cell, {"accent1": "4F81BD"}) == painted
    assert solid_colour(cell, {"accent1": "4F81BD"}, see_through=True) == under


def test_a_cell_with_no_properties_or_no_solid_fill_paints_no_colour():
    assert solid_colour(None, {}) is None
    assert solid_colour(parse_xml(f"<a:tcPr {nsdecls('a')}><a:noFill/></a:tcPr>"), {}) is None


def test_a_master_with_no_theme_part_is_rejected():
    class _Part:
        def part_related_by(self, reltype):
            raise KeyError(reltype)

    with pytest.raises(ThemeError, match="no theme part"):
        read_theme_xml(types.SimpleNamespace(part=_Part()))
