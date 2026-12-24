"""The beats view: a build's reveal order as words.

`.content.md`'s sibling. Both are derived from the same `to_dict()`, so neither can
disagree with the manifest — what these check is that a reader learns the right thing.
"""

from __future__ import annotations

from deckwright.compile.beats import render_beats


def _slide(index, animations, shapes=(), title=None):
    named = list(shapes)
    if title:
        named.insert(0, {"name": f"s{index}.chrome.title", "lines": [title]})
    return {"index": index, "animations": animations, "shapes": named}


def test_a_deck_that_does_not_animate_says_so():
    out = render_beats({"deck": "d.pptx", "slides": [{"index": 1}]})
    assert "Nothing on this deck animates." in out


def test_a_slide_is_headed_by_its_title_not_only_its_index():
    """A count of animated slides reports no change when an animation moves to a different
    slide. Keying the section to the title is what makes that visible in a diff."""
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(
                    4,
                    [{"kind": "click_sequence", "clicks": 1, "steps": [["s4.p1.card#1"]]}],
                    title="It was one bug, not a bad launch",
                )
            ],
        }
    )
    assert "## Slide 4 · It was one bug, not a bad launch" in out


def test_a_beat_reads_back_the_words_that_arrive_in_it():
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(
                    1,
                    [
                        {
                            "kind": "click_sequence",
                            "clicks": 2,
                            "steps": [["s1.p1.callouts#1"], ["s1.p1.callouts#2"]],
                        }
                    ],
                    shapes=[
                        {"name": "s1.p1.callouts#1", "lines": ["The turn"]},
                        {"name": "s1.p1.callouts#2", "lines": ["The cost"]},
                    ],
                )
            ],
        }
    )
    assert "1. The turn" in out
    assert "2. The cost" in out


def test_the_click_total_counts_clicks_not_beats():
    """`animate: together` spends one click however many groups its components returned,
    and an interactive reveal spends none. Summing steps overstates both."""
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(1, [{"kind": "click_build", "clicks": 1, "steps": [["a", "b", "c", "d"]]}]),
                _slide(
                    2,
                    [{"kind": "click_reveals", "clicks": 0, "steps": [["x"]], "trigger": "q"}],
                ),
            ],
        }
    )
    assert "2 of 2 slide(s) animate · 1 click(s) · 1 interactive trigger(s)" in out


def test_a_trigger_is_named_by_its_words_not_by_the_shape_that_carries_them():
    """A card's plate is drawn first and says nothing, so `click **s1.q.card#1**` would
    tell a reader nothing about which card to click."""
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(
                    1,
                    [
                        {
                            "kind": "click_reveals",
                            "clicks": 0,
                            "steps": [["s1.a.card#2"]],
                            "trigger": "s1.q.card#1",
                        }
                    ],
                    shapes=[
                        {"name": "s1.q.card#1"},
                        {"name": "s1.q.card#2", "lines": ["What broke?"]},
                        {"name": "s1.a.card#2", "lines": ["The cache key"]},
                    ],
                )
            ],
        }
    )
    assert "- click **What broke?** → The cache key" in out


def test_a_chart_build_names_its_axes_click_rather_than_one_shape():
    """The manifest records the frame, once. What the audience sees is the axes and then
    one part per click, and a reader counting shapes would read it as a single reveal."""
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(1, [{"kind": "chart_build", "clicks": 4, "steps": [["s1.p1.chart"]]}])
            ],
        }
    )
    assert "1. the chart's axes and gridlines" in out
    assert out.count("one of the chart's parts") == 3


def test_a_beat_that_carries_no_words_names_its_shapes_instead():
    """A `rule` or an `icon` says nothing. An empty bullet would read as a beat that
    reveals nothing at all."""
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(1, [{"kind": "click_sequence", "clicks": 1, "steps": [["s1.p1.rule#1"]]}])
            ],
        }
    )
    assert "*(1 shape(s), no words: s1.p1.rule#1)*" in out


def test_a_manifest_with_no_click_count_counts_each_step_as_one():
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [_slide(1, [{"kind": "click_sequence", "steps": [["a"], ["b"]]}])],
        }
    )
    assert "2 click(s)" in out


def test_a_table_beat_reads_its_cells_not_its_empty_frame():
    """The click names the table's frame, and the words are on its cells' records."""
    shapes = [
        {"name": "s1.p1.table#1"},
        {"name": "s1.p1.table.r1c1", "lines": ["Judgement"]},
        {"name": "s1.p1.table.r1c2", "lines": ["Observation"]},
    ]
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(
                    1,
                    [{"kind": "click_sequence", "clicks": 1, "steps": [["s1.p1.table#1"]]}],
                    shapes,
                )
            ],
        }
    )
    assert "1. Judgement · Observation" in out


def test_a_flow_step_reads_its_own_words_not_the_whole_flows():
    """A step's plate says nothing; its words are on the shape beside it."""
    shapes = [
        {"name": "s1.p1.flow#1"},
        {"name": "s1.p1.flow#2", "lines": ["Arrives"]},
        {"name": "s1.p1.flow#3"},
        {"name": "s1.p1.flow#4", "lines": ["Shakes"]},
    ]
    steps = [["s1.p1.flow#1", "s1.p1.flow#2"], ["s1.p1.flow#3", "s1.p1.flow#4"]]
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(1, [{"kind": "click_sequence", "clicks": 2, "steps": steps}], shapes)
            ],
        }
    )
    assert "1. Arrives\n" in out and "2. Shakes\n" in out


def test_a_paragraph_beat_reads_its_own_paragraph_not_the_whole_list():
    steps = [["s1.p1.bullets#1 ¶1"], ["s1.p1.bullets#1 ¶2"]]
    shape = {"name": "s1.p1.bullets#1", "lines": ["•  alpha", "•  beta"]}
    out = render_beats(
        {
            "deck": "d.pptx",
            "slides": [
                _slide(1, [{"kind": "click_sequence", "clicks": 2, "steps": steps}], [shape])
            ],
        }
    )
    assert "1. alpha\n2. beta\n" in out


def test_a_paragraph_beat_with_no_words_names_its_step_not_the_whole_list():
    shape = {"name": "s1.p1.bullets#1", "lines": ["•  alpha", ""]}
    anim = {"kind": "click_sequence", "clicks": 1, "steps": [["s1.p1.bullets#1 ¶2"]]}
    out = render_beats({"deck": "d.pptx", "slides": [_slide(1, [anim], [shape])]})
    assert "1. *(1 shape(s), no words: s1.p1.bullets#1 ¶2)*" in out


def test_a_hidden_slide_is_marked_beside_its_title():
    step = [{"kind": "click_sequence", "clicks": 1, "steps": [["s2.p1.card#1"]]}]
    hidden = {**_slide(2, step, title="Backup"), "hidden": True}
    out = render_beats({"deck": "d.pptx", "slides": [_slide(1, step, title="Shown"), hidden]})
    assert "## Slide 1 · Shown\n" in out
    assert "## Slide 2 · Backup *(hidden)*\n" in out


def test_a_captioned_table_beat_reads_its_cells_then_its_caption():
    shapes = [
        {"name": "s1.p1.table#1"},
        {"name": "s1.p1.table.r1c1", "lines": ["Judgement"]},
        {"name": "s1.p1.table.r1c2", "lines": ["Observation"]},
        {"name": "s1.p1.table.caption", "lines": ["Source: the survey"]},
    ]
    step = [["s1.p1.table#1", "s1.p1.table.caption"]]
    anim = {"kind": "click_sequence", "clicks": 1, "steps": step}
    out = render_beats({"deck": "d.pptx", "slides": [_slide(1, [anim], shapes)]})
    assert "1. Judgement · Observation · Source: the survey\n" in out


def test_a_caption_revealed_with_a_worded_placement_keeps_its_words():
    shapes = [
        {"name": "s1.p1.card", "lines": ["Verdict"]},
        {"name": "s1.p2.table#1"},
        {"name": "s1.p2.table.r1c1", "lines": ["Judgement"]},
        {"name": "s1.p2.table.caption", "lines": ["Source: the survey"]},
    ]
    step = [["s1.p1.card", "s1.p2.table#1", "s1.p2.table.caption"]]
    anim = {"kind": "click_sequence", "clicks": 1, "steps": step}
    out = render_beats({"deck": "d.pptx", "slides": [_slide(1, [anim], shapes)]})
    assert "1. Verdict · Source: the survey\n" in out


def test_a_movie_that_starts_with_its_slide_adds_no_beat(project):
    import json

    from PIL import Image

    from deckwright.compile import build_deck
    from deckwright.conform.clip import write_clip
    from deckwright.qa.motion import check_beats
    from deckwright.theme import load_theme

    write_clip(project / "clip.mp4")
    Image.new("RGB", (64, 36), (34, 68, 102)).save(project / "still.png")

    def said(fields: str) -> tuple[str, list[str]]:
        (project / "m.deck.yaml").write_text(
            "theme: testtheme\nout: out/M.pptx\n---\ntitle: Watch\nanimate: one_at_a_time\nplace:\n"
            "  - at: {cols: left-half}\n    bullets: {items: [alpha, beta]}\n"
            "  - at: {cols: right-half}\n    animate: none\n"
            f"    video: {{src: clip.mp4, poster: still.png, alt: Clip{fields}}}\n"
        )
        built = build_deck(project / "m.deck.yaml", theme_path=project / "testtheme.yaml")
        manifest = json.loads(built.manifest.read_text())
        found = check_beats(manifest, load_theme(str(project / "testtheme.yaml")))
        beats = built.deck.with_suffix(".beats.md").read_text()
        return beats.split("\n## ", 1)[1], [f.detail for f in found]

    beats, found = said("")
    assert beats.startswith("Slide 1 · Watch\n")
    assert "1. alpha\n" in beats and "2. beta\n" in beats and "3." not in beats
    assert found == ["animate: one_at_a_time — 2 click(s), 2 shapes, beats of 1, 1"]
    assert said(", play: auto") == (beats, found)
