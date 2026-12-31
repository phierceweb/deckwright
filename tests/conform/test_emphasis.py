"""The marked phrases of the exercises, as the deck draws them and as its manifest says it did."""

from __future__ import annotations

import json

from pptx import Presentation

from deckwright.conform.blocks import block_slides
from deckwright.conform.demo import demo
from deckwright.conform.emphasis import emphasis_slides
from deckwright.utils.links import spans

# The ground marked words stand on, and the colour `base` gives them there.
ON = {
    "FFFFFF": "1F5FA8",
    "F2F4F7": "1F5FA8",
    "E3E6EA": "1F5FA8",
    "1F5FA8": "E1D9EC",
    "5F6672": "E9E2F1",
    "12161B": "BE7255",
}


def _paragraphs(shape):
    if shape.has_text_frame:
        return shape.text_frame.paragraphs
    return [p for row in shape.table.rows for cell in row.cells for p in cell.text_frame.paragraphs]


def test_every_marked_phrase_is_drawn_bold_in_the_colour_of_the_ground_it_stands_on(tmp_path):
    """Over a photograph no one colour is known to read, so there a phrase keeps its line's ink."""
    marked = {k: v for k, v in block_slides().items() if k in ("swatches", "grid-rows")}
    deck = demo("base", tmp_path, exercises=emphasis_slides() | marked)
    manifest = json.loads(deck.with_suffix(".manifest.json").read_text())

    drawn, expected, recorded = {}, {}, {}
    for slide, built in zip(Presentation(str(deck)).slides, manifest["slides"], strict=True):
        shapes = {shape.shape_id: shape for shape in slide.shapes}
        for record in built["shapes"]:
            phrases = [s.words for line in record.get("typed", []) for s in spans(line) if s.marked]
            for phrase in phrases:
                [run] = [
                    r
                    for p in _paragraphs(shapes[record["shape_id"]])
                    for r in p.runs
                    if r.text == phrase
                ]
                at = (record["name"], phrase)
                drawn[at] = (run.font.bold, str(run.font.color.rgb))
                there = ON.get(record["bg"])
                expected[at] = (True, there or record["fg"])
                recorded[at] = (record.get("emphasis"), there)
    assert drawn == expected
    assert {at: said for at, said in recorded.items() if said[0] != said[1]} == {}
    assert len(drawn) == 37
