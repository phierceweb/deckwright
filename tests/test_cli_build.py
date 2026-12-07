import textwrap

import pytest
from pw_foundation.exceptions import FlowException
from typer.testing import CliRunner

from deckwright.cli import app
from deckwright.cli._run import run_cli
from deckwright.errors import ThemeError

runner = CliRunner()

THEME = """
    name: cli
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
      margin: {top: 4%, right: 5%, bottom: 7%, left: 5%}
      columns: 12
      gutter: 1.5%
      body_top: 23%
"""


@pytest.fixture
def project(tmp_path, synthetic_template):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "t.pptx").write_bytes(synthetic_template.read_bytes())
    (tmp_path / "cli.yaml").write_text(textwrap.dedent(THEME))
    (tmp_path / "d.deck.yaml").write_text("theme: cli\nout: Demo.pptx\n---\ntitle: Hello\n")
    return tmp_path


def test_build_reports_the_deck_and_slide_count(project):
    result = runner.invoke(
        app, ["build", str(project / "d.deck.yaml"), "--theme", str(project / "cli.yaml")]
    )
    assert result.exit_code == 0, result.output
    assert "1 slide" in result.output
    assert (project / "Demo.pptx").is_file()


def test_build_reports_where_the_manifest_went(project):
    """The manifest path is never passed in and never printed anywhere else, so this
    line is the only thing that tells an author where `deckwright qa` should look."""
    result = runner.invoke(
        app, ["build", str(project / "d.deck.yaml"), "--theme", str(project / "cli.yaml")]
    )
    assert result.exit_code == 0, result.output
    manifest = project / "Demo.manifest.json"
    assert manifest.is_file()
    assert f"manifest -> {manifest}" in result.output


def test_build_honours_the_out_flag(project, tmp_path):
    dest = tmp_path / "custom.pptx"
    result = runner.invoke(
        app,
        [
            "build",
            str(project / "d.deck.yaml"),
            "--theme",
            str(project / "cli.yaml"),
            "--out",
            str(dest),
        ],
    )
    assert result.exit_code == 0, result.output
    assert dest.is_file()


REFUSED_THREE_TIMES = """\
theme: cli
out: Demo.pptx
---
title: Fits
---
title: Too much copy
place:
- at: {{cols: full}}
  prose:
    paragraphs: [{long}, {long}, {long}, {long}, {long}, {long}]
---
title: Also fits
---
title: One step
place:
- at: {{cols: full}}
  flow:
    items:
    - head: Only
---
title: One step again
place:
- at: {{cols: full}}
  flow:
    items:
    - head: Only
"""


def test_build_reports_every_refused_slide_and_writes_no_deck(project, capsys):
    """Slide 3 builds and slides 2, 4 and 5 are refused: one run names all three, and the
    deck is left unwritten, as a single refusal leaves it."""
    long = '"' + "Words to wrap at the capped measure. " * 40 + '"'
    spec = project / "d.deck.yaml"
    spec.write_text(REFUSED_THREE_TIMES.format(long=long))

    with pytest.raises(SystemExit) as stop:
        run_cli(app, args=["build", str(spec), "--theme", str(project / "cli.yaml")])

    assert stop.value.code == 1
    err = " ".join(capsys.readouterr().err.split())
    assert "slide 2: slide 2 (component 'prose'):" in err
    assert "split the slide or shorten the copy" in err
    for n in (4, 5):
        assert f"slide {n}: slide {n} (component 'flow'): a flow needs at least 2 steps" in err
    assert not (project / "Demo.pptx").exists()
    assert not (project / "Demo.manifest.json").exists()


def _refusal(project, slides):
    """What ``build`` raises for a deck of ``slides``."""
    from deckwright.compile import build_deck

    spec = project / "d.deck.yaml"
    spec.write_text("theme: cli\nout: Demo.pptx\n---\n" + "\n---\n".join(slides) + "\n")
    with pytest.raises(FlowException) as stop:
        build_deck(spec, theme_path=project / "cli.yaml")
    return stop.value


def test_one_refused_slide_prints_its_own_message_alone(project):
    short = "title: One step\nplace:\n- {at: {cols: full}, flow: {items: [{head: Only}]}}"
    refusal = _refusal(project, ["title: Fits", short])
    assert str(refusal).startswith("slide 2 (component 'flow'): a flow needs at least 2 steps")
    assert "\n" not in str(refusal) and "could not be laid out" not in str(refusal)


def test_an_error_that_is_not_a_refused_layout_stops_the_build_at_once(project):
    """A role no theme has is the theme's error, raised alone, the refusal before it unsaid."""
    short = "title: One step\nplace:\n- {at: {cols: full}, flow: {items: [{head: Only}]}}"
    unknown = "title: T\nplace:\n- {at: {cols: full}, rule: {color: nosuchrole}}"
    refusal = _refusal(project, [short, unknown])
    assert isinstance(refusal, ThemeError)
    assert "nosuchrole" in str(refusal) and "could not be laid out" not in str(refusal)


def _need_soffice():
    import shutil

    if not shutil.which("soffice"):
        pytest.skip("no LibreOffice on this machine")


def _need_chrome():
    from deckwright.services.chrome import resolve_chrome

    try:
        resolve_chrome(None)
    except Exception:
        pytest.skip("no Chrome/Chromium binary available")


def test_render_writes_a_contact_sheet_when_asked(clean_manifest_deck, tmp_path):
    _need_soffice()
    deck, _ = clean_manifest_deck
    out = tmp_path / "r"
    result = runner.invoke(
        app, ["render", str(deck), "--outdir", str(out), "--contact-sheet", "--cols", "2"]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[-1] == f"contact sheet -> {out / 'contact_sheet.png'}"
    assert (out / "contact_sheet.png").is_file()


def test_shot_renders_an_html_file_beside_itself(tmp_path):
    _need_chrome()
    page = tmp_path / "card.html"
    page.write_text(
        "<html><body><div style='width:200px;height:100px;background:#123'></div></body></html>"
    )
    result = runner.invoke(app, ["shot", str(page), "--width", "400"])
    assert result.exit_code == 0, result.output
    assert result.stdout == f"wrote {page.with_suffix('.png')}\n"
    assert page.with_suffix(".png").is_file()


def test_qa_without_its_renderer_says_which_checks_need_none(clean_manifest_deck, tmp_path):
    deck, manifest = clean_manifest_deck
    result = runner.invoke(
        app,
        ["qa", str(deck), "--manifest", str(manifest), "--outdir", str(tmp_path / "qa")],
        env={"DECKWRIGHT_SOFFICE": "/nonexistent/soffice"},
    )
    assert result.exit_code != 0
    assert "Or re-run with --no-render for the checks that need no external tool" in str(
        result.exception
    )
