"""The emphasis exercises: a marked phrase in every component whose copy can carry one."""

from __future__ import annotations

from typing import Any


def emphasis_slides() -> dict[str, dict[str, Any]]:
    """Every exercise in this family, keyed by name."""
    return {
        "emphasis": {
            "kicker": "SETTING WORDS *APART*",
            "chrome": {"kicker": {"ink": "ink"}},
            "title": "Marked words take *the ground's own colour*",
            "subtitle": "One phrase to a line, *in bold*",
            "place": [
                {
                    "at": {"cols": "left-half", "rows": {"from": 0, "to": 6}},
                    "bullets": {
                        "heading": "In a *list*",
                        "items": [
                            "A *phrase* in a point",
                            "One with [a *link* inside](https://example.com/link)",
                            r"And one that shows its \*asterisks\*",
                        ],
                    },
                },
                {
                    "at": {"cols": "right-half", "rows": {"from": 0, "to": 6}},
                    "card": {"heading": "On a *plate*", "body": "In its *line* of copy."},
                },
                {
                    "at": {"cols": "full", "rows": {"from": 7, "to": 12}},
                    "prose": {
                        "paragraphs": ["A sentence set as a quotation, *its point* marked."],
                        "cite": "A *source*",
                    },
                },
            ],
        },
        "emphasis-figures": {
            "title": "Marked words *beside figures*",
            "place": [
                {
                    "at": {"cols": "full", "rows": "top-half"},
                    "stats": {
                        "items": [
                            {"value": "*42*", "label": "the *first* measure"},
                            {"value": "68", "label": "the second"},
                        ],
                        "caption": "Counted *by hand*",
                    },
                },
                {
                    "at": {"cols": "left-half", "rows": {"from": 7, "to": 12}},
                    "versus": {
                        "left": {"value": "*2*", "label": "by *hand*", "highlight": True},
                        "right": {"value": "1", "label": "by post", "note": "in *March*"},
                    },
                },
                {
                    "at": {"cols": "right-half", "rows": {"from": 7, "to": 12}},
                    "diverge": {
                        "items": [
                            {"label": "*Up*", "value": 3, "note": "*more*"},
                            {"label": "Down", "value": -2},
                        ]
                    },
                },
            ],
        },
        "emphasis-diagrams": {
            "title": "Marked words *in a diagram*",
            "place": [
                {
                    "at": {"cols": "left-half", "rows": {"from": 0, "to": 9}},
                    "fanout": {
                        "source": "*publish*",
                        "items": [{"text": "A *digest*"}, {"text": "A feed"}],
                    },
                },
                {
                    "at": {"cols": "right-half", "rows": {"from": 0, "to": 6}},
                    "callouts": {
                        "heading": "What it *buys*",
                        "items": [{"head": "One *thing*", "body": "And its *line*."}],
                    },
                },
                {
                    "at": {"cols": "right-third", "rows": {"from": 6, "to": 10}},
                    "ellipse": {"label": "*1*"},
                },
                {
                    "at": {"cols": "full", "rows": {"from": 10, "to": 12}},
                    "nav": {"items": ["*Why*", "How"], "active": "How"},
                },
            ],
        },
        "emphasis-dark": {
            "background": "inverse",
            "title": "Marked words *on a dark ground*",
            "place": [
                {
                    "at": {"cols": "left-half", "rows": {"from": 0, "to": 9}},
                    "table": {
                        "header": ["Day", "*Visits*"],
                        "rows": [["Saturday", "*620*"], ["*Sunday*", "0"]],
                        "caption": "Source: *made-up counts*",
                    },
                },
                {
                    "at": {"cols": "right-half", "rows": {"from": 0, "to": 9}},
                    "code": {"heading": "As *written*", "lines": ["x = 2 *y* 3"]},
                },
            ],
        },
        "emphasis-picture": {
            "title": "Over a picture, *in the line's own ink*",
            "place": [
                {
                    "at": {"cols": "full"},
                    "image": {
                        "src": "{photo}",
                        "alt": "A photograph, for *what is set over it*",
                        "over": [{"text": "Words *marked* over a photograph"}],
                    },
                }
            ],
        },
    }
