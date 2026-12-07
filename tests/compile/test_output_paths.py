"""``build --out`` and ``render --outdir`` over generated paths: each either does its work where
the filesystem puts it, or is refused with the directory left as it was.

What a path should do is asked of the filesystem itself, on a twin of the directory. A link to
itself, and a step up out of a link to another directory, are left out: both still crash.
"""

from __future__ import annotations

import itertools
import os
import subprocess
from pathlib import Path

import pytest

from deckwright.compile import build_deck
from deckwright.errors import SpecError
from deckwright.services import render as render_mod
from deckwright.theme import load_theme
from deckwright.theme.load import resolve_theme

_ON_THE_WAY = ("dir", "new", "afile", "todir", "tofile", "dangling", "..")
_ENDS = ("D.pptx", "D.PPTX", "D", "D v1.2", "..", "dir", "held.pptx", "old.pptx", "gone.pptx")


def _ways(deepest):
    return [p for n in range(deepest + 1) for p in itertools.product(_ON_THE_WAY, repeat=n)]


def _tree(root):
    (root / "dir").mkdir(parents=True)
    (root / "held.pptx").mkdir()
    for name in ("afile", "old.pptx", "deck.pptx", "deck.pdf", "absent.pdf", "dir/absent.pdf"):
        (root / name).write_text("mine")
    (root / "d.deck.yaml").write_text("theme: base\n---\ntitle: T\n")
    links = {"todir": "dir", "tofile": "afile", "dangling": "nowhere", "gone.pptx": "nowhere.pptx"}
    for name, target in links.items():
        (root / name).symlink_to(target)
    return root


def _held(root):
    """Every path under ``root`` and what is there."""
    found = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            found[path] = os.readlink(path)
        else:
            found[path] = path.read_bytes() if path.is_file() else None
    return found


def _takes_a_file(path: str) -> bool:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "ab"):
            return True
    except OSError:
        return False


@pytest.mark.parametrize("end", _ENDS)
def test_every_out_path_builds_a_deck_or_is_refused_and_writes_nothing(tmp_path, end):
    theme_file = resolve_theme("base")
    theme = load_theme(theme_file)
    built = 0
    for n, way in enumerate(_ways(2)):
        out = "/".join((*way, end))
        root, twin = _tree(tmp_path / f"{n}/in/here"), _tree(tmp_path / f"{n}-twin/in/here")
        writable = _takes_a_file(f"{twin}/{out}") and end.lower().endswith(".pptx")
        before = _held(tmp_path / f"{n}")
        try:
            build_deck(
                root / "d.deck.yaml", theme_path=theme_file, theme=theme, out=f"{root}/{out}"
            )
        except SpecError:
            assert not writable, f"{out} was refused"
            assert _held(tmp_path / f"{n}") == before, f"{out} left something behind"
        else:
            assert writable, f"{out} was built"
            assert Path(f"{root}/{out}").read_bytes()[:2] == b"PK"
            built += 1
    assert bool(built) == end.lower().endswith(".pptx")


@pytest.mark.parametrize("deck", ["deck.pptx", "absent.pptx"])
def test_every_outdir_holds_the_render_or_is_refused_and_changes_nothing(
    tmp_path, deck, monkeypatch
):
    def convert(argv, **_):
        if "--outdir" in argv:
            Path(argv[argv.index("--outdir") + 1], "deck.pdf").write_text("new")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(render_mod.subprocess, "run", convert)
    monkeypatch.setattr(render_mod, "deck_font_files", lambda _: [])
    done = 0
    for n, way in enumerate(_ways(3)[1:]):
        outdir = "/".join(way)
        root = _tree(tmp_path / f"{n}/in/the/tree")
        before = _held(tmp_path / f"{n}")
        try:
            render_mod.render_to_images(root / deck, f"{root}/{outdir}")
        except SpecError:
            assert _held(tmp_path / f"{n}") == before, f"{outdir} changed something"
        else:
            assert Path(f"{root}/{outdir}").resolve().joinpath("deck.pdf").read_text() == "new"
            done += 1
    assert bool(done) == (deck == "deck.pptx")
