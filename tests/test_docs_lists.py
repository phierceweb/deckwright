"""What a page lists or prints as a figure, held against the code or the page itself.
`tests/test_docs.py` holds the vocabularies; these are the lists a reader trusts to be whole."""

from __future__ import annotations

import ast
import pathlib
import re

import pytest

from deckwright.theme.defaults import default_theme
from deckwright.theme.load import load_theme

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
# The index of the others, which is a list and has no contents of its own.
PAGES = sorted(p for p in DOCS.glob("*.md") if p.name != "README.md")


def _anchor(heading: str) -> str:
    """The anchor GitHub gives a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).strip().replace(" ", "-")


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_a_page_lists_every_section_in_its_contents(page):
    text = re.sub(r"^```.*?^```", "", page.read_text(), flags=re.S | re.M)
    contents = re.search(r"^## Table of Contents$(.*?)(?=^##)", text, re.S | re.M).group(1)
    listed = re.findall(r"^ *- \[.*?\]\(#([^)]+)\)", contents, re.M)
    headings = re.findall(r"^(#+) (.+)$", text, re.M)
    sections = [_anchor(h) for level, h in headings if level == "##" and h != "Table of Contents"]
    assert [s for s in sections if s not in listed] == [], "sections the contents leave out"
    every = {_anchor(h) for _, h in headings}
    assert [a for a in listed if a not in every] == [], "contents rows that go nowhere"


def test_the_root_readme_lists_every_page():
    """It promises "every document in the tree", to a reader who has only that page."""
    listed = set(re.findall(r"^- \[([\w-]+\.md)\]", (ROOT / "README.md").read_text(), re.M))
    assert listed == {p.name for p in PAGES}


def _rows(doc: str, first: str) -> dict[str, list[str]]:
    """The rows of the table whose first header cell is ``first``, by their own first cell."""
    table = re.search(
        rf"^\| {re.escape(first)} \|.*?(?=\n\n)", (DOCS / doc).read_text(), re.S | re.M
    )
    cells = [[c.strip() for c in row.strip("|").split("|")] for row in table.group(0).split("\n")]
    return {row[0]: row[1:] for row in cells[2:]}


def test_the_type_table_prints_the_fallback_and_base():
    fallback, base = default_theme().ramp, load_theme("base").ramp
    twice = default_theme(slide_w=26.666, slide_h=15.0).ramp
    printed = _rows("theme.md", "Rung")
    assert printed == {
        f"`{name}`": [
            f"{style.rung:g}",
            f"{style.size:.1f}pt",
            f"{twice[name].size:.1f}pt",
            f"{base[name].size:.0f}pt",
        ]
        for name, style in fallback.items()
    }


def test_the_grid_table_prints_the_fallback_and_base():
    grids = default_theme().grid, load_theme("base").grid
    sides = {
        "left / right margin": ("left", "width"),
        "top margin": ("top", "height"),
        "bottom margin": ("bottom", "height"),
        "gutter": ("gutter", "width"),
        "`body_top`": ("body_top", "height"),
    }
    expected = {}
    for row, (side, of) in sides.items():
        fraction, stated = (getattr(g, f"{side}_frac") for g in grids)
        inches, based = (getattr(g, side) for g in grids)
        expected[row] = [(fraction, of, f"{inches:.3f}in"), (f"{stated:.1%}", f"{based:.3f}in")]
    printed = _rows("theme.md", "Fraction")
    columns = printed.pop("columns")
    assert columns == [
        str(grids[0].columns),
        f"`col_w` {grids[0].col_w:.3f}in",
        f"{grids[1].columns}, `col_w` {grids[1].col_w:.3f}in",
    ]
    assert printed.keys() == expected.keys()
    for row, (fraction, inches, base) in printed.items():
        (value, of, at), (stated, based) = expected[row]
        assert (float(fraction.split()[0]), fraction.split()[-1], inches) == (value, of, at), row
        percent, size = base.split(", ")
        assert (float(percent.strip("%")), size) == (float(stated.strip("%")), based), row


def _severities(tree: ast.AST) -> set[str]:
    return {
        node.attr.lower()
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and ast.unparse(node.value) == "Severity"
    }


def _checks() -> dict[str, set[str]]:
    """Every check `qa` can report and the severities it reports it at, read off each call. One
    whose call names a variable takes what its function sets, or its module where a helper does."""
    found: dict[str, set[str]] = {}
    for path in (ROOT / "src/deckwright/qa").glob("*.py"):
        module = ast.parse(path.read_text())
        for function in (n for n in module.body if isinstance(n, ast.FunctionDef)):
            for call in ast.walk(function):
                if not isinstance(call, ast.Call) or ast.unparse(call.func) != "Finding":
                    continue
                given = {k.arg: k.value for k in call.keywords}
                levels = _severities(given["severity"])
                levels = levels or _severities(function) or _severities(module)
                found.setdefault(ast.literal_eval(given["check"]), set()).update(levels)
    return found


def test_the_table_of_checks_gives_each_its_severity_and_what_to_do():
    checks = _checks()
    printed = _rows("qa.md", "Finding")
    assert printed.keys() == {f"`{name}`" for name in checks}
    stated = {
        row: set(re.findall(r"`(error|warn|info)`", cells[0])) for row, cells in printed.items()
    }
    assert stated == {f"`{name}`": levels for name, levels in checks.items()}
    assert [row for row, cells in printed.items() if len(cells[1].split()) < 4] == []
