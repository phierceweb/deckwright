"""The diagram exercises: badges, connectors, flows, rules and rendered panels."""

from __future__ import annotations

from typing import Any

from deckwright.conform.charts import CATEGORY_ROWS, CHART_ALT


def diagram_slides() -> dict[str, dict[str, Any]]:
    """Every exercise in this family, keyed by name."""
    return {
        "ellipses": {
            "title": "Numbered badges",
            "place": [
                {
                    "at": {"cols": {"from": 0, "to": 2}, "rows": {"from": 0, "to": 3}},
                    "ellipse": {"label": "1"},
                },
                {
                    "at": {"cols": {"from": 2, "to": 4}, "rows": {"from": 0, "to": 3}},
                    "ellipse": {"label": "2"},
                },
                {
                    "id": "third",
                    "at": {"cols": {"from": 4, "to": 6}, "rows": {"from": 0, "to": 3}},
                    "ellipse": {"label": "3"},
                },
                {
                    "at": {"cols": {"from": 6, "to": 8}, "rows": {"from": 0, "to": 3}},
                    "connector": {"from": "third", "to": "last", "arrow": "end"},
                },
                {
                    "id": "last",
                    "at": {"cols": {"from": 8, "to": 11}, "rows": {"from": 0, "to": 3}},
                    "card": {"heading": "Third", "body": "Where it ends."},
                },
            ],
        },
        "connected": {
            "title": "A flow of three steps",
            "place": [
                {
                    "id": "a",
                    "at": {"cols": {"from": 0, "to": 3}, "rows": {"from": 1, "to": 4}},
                    "card": {"heading": "First", "body": "Where it starts."},
                },
                {
                    "id": "b",
                    "at": {"cols": {"from": 4, "to": 7}, "rows": {"from": 1, "to": 4}},
                    "card": {"heading": "Then", "body": "What follows."},
                },
                {
                    "id": "c",
                    "at": {"cols": {"from": 8, "to": 11}, "rows": {"from": 1, "to": 4}},
                    "card": {"heading": "Last", "body": "Where it ends."},
                },
                {"connector": {"from": "a", "to": "b"}},
                {"connector": {"from": "b", "to": "c", "kind": "elbow"}},
            ],
        },
        "hung-columns": {
            "title": "What hangs under a table's columns",
            "place": [
                {
                    "id": "slots",
                    "at": {"cols": "full"},
                    "align": "center",
                    "table": {"rows": [list(range(9))], "rules": "grid"},
                },
                {"at": {"below": "slots", "column": 0}, "card": {"heading": "a"}},
                {
                    "at": {"below": "slots", "column": 1},
                    "card": {"heading": "b", "body": "1 + 1", "pair": "surface"},
                },
                {
                    "id": "c",
                    "at": {"below": "slots", "column": 4},
                    "ellipse": {"label": "c", "rung": "body"},
                },
                {
                    "id": "d",
                    "at": {"below": "c"},
                    "ellipse": {"label": "d", "rung": "body"},
                },
                {"connector": {"from": "c", "to": "d", "arrow": "end"}},
                {
                    "id": "why",
                    "at": {"below": "d", "cols": "full"},
                    "callouts": {"items": [{"head": "Two keys, one slot"}]},
                },
                {
                    "at": {"below": "why", "cols": "full"},
                    "align": "center",
                    "prose": {"paragraphs": ["The line under them."], "rung": "subtitle"},
                },
            ],
        },
        "hung-settled": {
            "title": "A group settled in its rows",
            "place": [
                {
                    "id": "sum",
                    "at": {"cols": "full"},
                    "anchor": "middle",
                    "align": "center",
                    "equation": {"tex": r"\alpha = \frac{n}{m}", "rung": "title"},
                },
                {
                    "at": {"below": "sum", "cols": "left-half"},
                    "card": {"heading": "n", "body": "Keys held."},
                },
                {
                    "at": {"below": "sum", "cols": "right-half"},
                    "card": {"heading": "m", "body": "Slots there are."},
                },
            ],
        },
        "hung-rows": {
            "title": "Uneven cards under a chart",
            "place": [
                {
                    "id": "trend",
                    "at": {"cols": "full", "rows": {"from": 0, "to": 6}},
                    "chart": {
                        "kind": "column",
                        "alt": CHART_ALT,
                        "data": [dict(r) for r in CATEGORY_ROWS],
                    },
                },
                {
                    "id": "wide",
                    "at": {"below": "trend", "cols": "left-two-thirds"},
                    "card": {"heading": "Up", "body": "Every quarter, and by more each time."},
                },
                {
                    "id": "narrow",
                    "at": {"below": "trend", "cols": "right-third"},
                    "card": {"heading": "91"},
                },
                {
                    "at": {"below": "wide", "cols": "left-third"},
                    "card": {"heading": "Next"},
                },
                {
                    "at": {"below": "narrow", "cols": "right-two-thirds"},
                    "card": {"heading": "And then"},
                },
            ],
        },
        "flow": {
            "title": "Four steps across",
            "place": [
                {
                    "at": {"cols": "full", "rows": "top-two-thirds"},
                    "flow": {
                        "numbered": True,
                        "current": 2,
                        "items": [
                            {"head": "Read", "body": "Start with the corpus."},
                            {"head": "Name", "body": "Then the vocabulary."},
                            {"head": "Build", "body": "One shape at a time."},
                            {"head": "Check", "body": "Look at the render."},
                        ],
                    },
                }
            ],
        },
        "flow-down": {
            "title": "The same run down the page",
            "place": [
                {
                    "at": {"cols": {"from": 0, "to": 7}},
                    "flow": {
                        "direction": "vertical",
                        "numbered": True,
                        "items": [
                            {"head": "Read", "body": "Start with the corpus."},
                            {"head": "Name", "body": "Then the vocabulary."},
                            {"head": "Build", "body": "One shape at a time."},
                        ],
                    },
                }
            ],
        },
        "flow-plain": {
            "title": "Three stages, unnumbered",
            "place": [
                {
                    "at": {"cols": "full", "rows": {"from": 1, "to": 7}},
                    "flow": {
                        "arrow": "none",
                        "items": [{"head": "Draft"}, {"head": "Review"}, {"head": "Ship"}],
                    },
                }
            ],
        },
        "rule": {
            "title": "A divider",
            "place": [{"at": {"cols": "full", "rows": {"from": 0, "to": 1}}, "rule": {}}],
        },
        "panel": {
            "title": "Reversed out of a panel",
            "chrome": {
                "title": {
                    "at": {"box": {"x": "6%", "y": "40%", "w": "30%", "h": "auto"}},
                    "ink": "inverse-ink",
                }
            },
            "place": [
                {
                    "at": {"box": {"x": "0%", "y": "0%", "w": "45%", "h": "100%"}},
                    "bleed": True,
                    "panel": {"pair": "inverse"},
                }
            ],
        },
        "animated": {
            "title": "Revealed on click",
            "animate": "one_at_a_time",
            "place": [
                {
                    "at": {"cols": {"from": 0, "to": 7}},
                    "bullets": {"items": ["Appears first", "Appears second", "Appears third"]},
                }
            ],
        },
    }
