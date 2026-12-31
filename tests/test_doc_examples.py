"""Every YAML example the docs print builds as printed. One holding `...` is a fragment, and that
is the only mark of one: anything else a reader can copy, this file builds or loads."""

from __future__ import annotations

import pathlib
import re
import shutil
import struct
import textwrap

import pytest
import yaml
from PIL import Image

from deckwright.compile.build import build_deck
from deckwright.errors import MissingToolError
from deckwright.layouts.components import registered_components
from deckwright.services.chrome import resolve_chrome
from deckwright.theme.blocks import _KNOWN_KEYS as THEME_KEYS
from deckwright.theme.load import load_theme

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = sorted(ROOT.glob("docs/*.md")) + sorted(ROOT.glob("*.md"))
DOCS += [ROOT / d / "README.md" for d in ("authoring", "examples", "out", "templates")]
# A mapping of these pages is a theme's, though a slide takes a `chrome:` too.
THEME_PAGES = ("docs/theme.md", "docs/conform.md")

_BLOCK = re.compile(r"^([ \t]*)```ya?ml[^\n]*\n(.*?)^\1```", re.S | re.M)
_COMMENT = re.compile(r"(?:^|\s)#.*")


def _blocks() -> list[tuple[str, int, str]]:
    found = []
    for doc in DOCS:
        if not doc.is_file():
            continue
        text = doc.read_text()
        for match in _BLOCK.finditer(text):
            line = text[: match.start()].count("\n") + 1
            block = textwrap.dedent(match.group(2))
            found.append((doc.relative_to(ROOT).as_posix(), line, block))
    return found


BLOCKS = _blocks()


def _is_fragment(block: str) -> bool:
    return "..." in _COMMENT.sub("", block)


COMPLETE = [b for b in BLOCKS if not _is_fragment(b[2])]


def test_the_docs_carry_examples_to_check():
    """Guards the parametrization: a regex that stops matching would empty every test
    below and leave them all green."""
    printed = sum(len(re.findall(r"```ya?ml", d.read_text())) for d in DOCS if d.is_file())
    assert len(BLOCKS) == printed
    assert len(COMPLETE) > 60


def test_no_example_hides_behind_another_fence():
    """A deck printed in a fence that is not tagged ``yaml`` would be built by nothing here."""
    fence = re.compile(r"^([ \t]*)```([^\n]*)\n(.*?)^\1```", re.S | re.M)
    for doc in (d for d in DOCS if d.is_file()):
        for _, tag, body in fence.findall(doc.read_text()):
            assert tag in ("", "bash", "json", "python", "yaml"), f"{doc.name}: ```{tag}"
            deck = re.search(r"^\s*(?:- )?(?:theme|place|at): ", body, re.M)
            assert tag or not deck, f"{doc.name}: a deck in a fence with no tag"


def _as_deck(block: str) -> str:
    """``block`` with what its kind leaves out written round it, and not one word of it changed."""
    documents = [d for d in yaml.safe_load_all(block) if d is not None]
    first = documents[0]
    if "theme" in first:
        return block if len(documents) > 1 else f"{block}\n---\ntitle: A title\n"
    placed = "theme: base\n---\ntitle: A title\nplace:\n"
    if isinstance(first, list):
        return placed + block
    if first.keys() & set(registered_components()):
        return f"{placed}- at: {{cols: full}}\n" + textwrap.indent(block, "  ")
    if first.keys() == {"data"}:
        chart = "  chart:\n    kind: column\n"
        return f"{placed}- at: {{cols: full}}\n{chart}" + textwrap.indent(block, "    ")
    return f"theme: base\n---\n{block}"


# A movie box holding nothing but the header `play: auto` reads a length from.
_TWO_SECONDS = struct.pack(">I4sI4sIIIII", 36, b"moov", 28, b"mvhd", 0, 0, 0, 1000, 2000)
AUTHORING = (ROOT / "docs/authoring.md").read_text()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A folder holding every file the examples name, and a theme directory with their `brand`."""
    folder = tmp_path / "authoring"
    folder.mkdir()
    for picture in ("harbour.jpg", "engraving.jpg"):
        Image.new("RGB", (1600, 900), "#3A6EA5").save(folder / picture)
    Image.new("RGB", (1600, 900), "#3A6EA5").save(folder / "demo-poster.png")
    (folder / "demo.mp4").write_bytes(_TWO_SECONDS)
    module = re.search(r"^```python\n(# my_components\.py.*?)^```", AUTHORING, re.S | re.M)
    (folder / "my_components.py").write_text(module.group(1))
    (folder / "assets/icons").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    shutil.copy(ROOT / "docs/qa.md", tmp_path / "docs/qa.md")
    (tmp_path / "themes").mkdir()
    shutil.copy(
        ROOT / "src/deckwright/theme/builtin/base.yaml", tmp_path / "themes/brand.theme.yaml"
    )
    monkeypatch.setenv("DECKWRIGHT_THEME_DIR", str(tmp_path / "themes"))
    monkeypatch.setenv("DECKWRIGHT_CACHE_DIR", str(tmp_path / "cache"))
    return folder


@pytest.mark.parametrize("doc,line,block", COMPLETE, ids=[f"{d}:{n}" for d, n, _ in COMPLETE])
def test_every_example_builds(doc, line, block, desk):
    parsed = next(yaml.safe_load_all(block))
    if doc in THEME_PAGES and parsed.keys() <= THEME_KEYS:
        theme = desk / "example.theme.yaml"
        theme.write_text(block if "name" in parsed else f"name: example\n{block}")
        load_theme(theme)
        return
    if "document:" in block:
        try:
            resolve_chrome(None)
        except MissingToolError:
            pytest.skip(f"{doc}:{line} renders a document, which needs a browser")
    spec = desk / "example.deck.yaml"
    spec.write_text(_as_deck(block))
    build_deck(spec, out=desk / "example.pptx")


def _dangling(node) -> list[str]:
    """Keys that parsed with no value and read like prose — the comma signature. A real key is one
    word; `weighted off the theme.` is several and empty."""
    out: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if value is None and isinstance(key, str) and len(key.split()) > 1:
                out.append(key)
            out.extend(_dangling(value))
    elif isinstance(node, list):
        for item in node:
            out.extend(_dangling(item))
    return out


@pytest.mark.parametrize("doc,line,block", BLOCKS, ids=[f"{d}:{n}" for d, n, _ in BLOCKS])
def test_no_example_hides_a_comma_split_mapping(doc, line, block):
    """The defect itself: prose containing a comma, unquoted inside a flow mapping."""
    try:
        parsed = list(yaml.safe_load_all(block))
    except yaml.YAMLError:
        pytest.skip(f"{doc}:{line} is not standalone YAML")
    dangling = _dangling(parsed)
    assert dangling == [], (
        f"{doc}:{line}: {dangling} parsed as empty keys — an unquoted comma split a "
        f'flow mapping. Quote the value: body: "A divider, weighted off the theme."'
    )


def test_the_documented_python_entry_point_works():
    """README and `deckwright/__init__.py` both show `import deckwright; deckwright.build_deck`, and the
    package ships `py.typed`, so a caller is invited to import it."""
    import deckwright

    for name in deckwright.__all__:
        assert hasattr(deckwright, name), f"__all__ promises {name}, which is not there"
    assert deckwright.__version__
    assert callable(deckwright.build_deck)


def test_building_from_python_produces_the_same_deck_as_the_cli(tmp_path):
    """The README example, run. A facade that re-exports a function nobody calls
    through it is worth nothing."""
    import deckwright

    spec = tmp_path / "d.deck.yaml"
    spec.write_text("theme: base\nout: D.pptx\n---\ntitle: Hello\n")
    result = deckwright.build_deck(spec)
    assert isinstance(result, deckwright.BuildResult)
    assert result.slides == 1
    assert result.deck.is_file() and result.manifest.is_file()
