"""The exercises that need a photograph or a movie.

``{photo}``, ``{portrait}`` and ``{clip}`` are filled in by the runner, not by the spec author.
"""

from __future__ import annotations

import copy
from typing import Any

SLIDES: dict[str, dict[str, Any]] = {}

SLIDES["photo"] = {
    "title": "A photograph carrying its own line",
    "place": [
        {
            "at": {"cols": "full", "rows": "top-two-thirds"},
            "image": {
                "src": "{photo}",
                "alt": "The exercise photograph",
                "over": [{"text": "Reversed out of the picture"}],
            },
        }
    ],
}
SLIDES["photo-background"] = {
    "title": "A title over a full-bleed photograph",
    "subtitle": "And the line beneath it",
    "background": {"image": "{photo}", "fit": "cover", "scrim": {"opacity": 0.6}},
}
SLIDES["photo-gradient"] = {
    "title": "A caption under a fading scrim",
    "place": [
        {
            "at": {"cols": "full", "rows": "top-two-thirds"},
            "anchor": "bottom",
            "image": {
                "src": "{photo}",
                "alt": "The exercise photograph",
                "scrim": {"gradient": "bottom"},
                "over": [{"text": "A caption in the dark end", "rung": "lead"}],
            },
        }
    ],
}
SLIDES["photo-crop"] = {
    "title": "A portrait shot cropped to a band",
    "place": [
        {
            "at": {"cols": "full", "rows": "top-third"},
            "image": {"src": "{portrait}", "alt": "The exercise portrait", "crop": "16:9"},
        }
    ],
}
SLIDES["photo-circles"] = {
    "title": "Three circular portraits",
    "place": [
        {
            "at": {"cols": "left-third", "rows": "top-half"},
            "image": {"src": "{portrait}", "alt": "The exercise portrait", "mask": "circle"},
        },
        {
            "at": {"cols": "mid-third", "rows": "top-half"},
            "image": {"src": "{portrait}", "alt": "The exercise portrait", "mask": "circle"},
        },
        {
            "at": {"cols": "right-third", "rows": "top-half"},
            "image": {"src": "{portrait}", "alt": "The exercise portrait", "mask": "circle"},
        },
    ],
}
SLIDES["photo-rounded"] = {
    "title": "A rounded plate of a picture",
    "place": [
        {
            "at": {"cols": "left-two-thirds", "rows": "top-half"},
            "image": {"src": "{photo}", "decorative": True, "mask": "rounded", "radius": 0.06},
        }
    ],
}
SLIDES["photo-contain"] = {
    "title": "The whole frame, letterboxed",
    "place": [
        {
            "at": {"cols": "full", "rows": {"from": 0, "to": 7}},
            "image": {"src": "{portrait}", "alt": "The exercise portrait", "fit": "contain"},
        }
    ],
}
SLIDES["photo-bleed"] = {
    "title": "A picture off the right edge",
    "chrome": {"title": {"at": {"box": {"x": "6%", "y": "36%", "w": "42%", "h": "16%"}}}},
    "place": [
        {
            "at": {"box": {"x": "55%", "y": "0%", "w": "45%", "h": "100%"}},
            "bleed": True,
            "image": {"src": "{portrait}", "alt": "The exercise portrait"},
        }
    ],
}
_BESIDE_A_MOVIE: list[dict[str, Any]] = [
    {
        "at": {"cols": {"from": 0, "to": 5}},
        "bullets": {"items": ["Who records it", "What it leaves out"]},
    },
    {
        "at": {"cols": {"from": 5, "to": 12}},
        "video": {"src": "{clip}", "poster": "{photo}", "alt": "The exercise movie"},
    },
]
SLIDES["video"] = {
    "title": "A movie beside what to watch for",
    "place": _BESIDE_A_MOVIE,
}
SLIDES["video-build"] = {
    "title": "A movie that arrives on its own click",
    "animate": "one_at_a_time",
    "place": copy.deepcopy(_BESIDE_A_MOVIE),
}
_POINTS, _MOVIE = copy.deepcopy(_BESIDE_A_MOVIE)
SLIDES["video-auto"] = {
    "title": "A movie that starts with its slide, and loops",
    "animate": "one_at_a_time",
    "place": [
        _POINTS,
        {**_MOVIE, "animate": "none", "video": {**_MOVIE["video"], "play": "auto", "loop": True}},
    ],
}


def photo_slides() -> dict[str, dict[str, Any]]:
    """Every picture and movie exercise, keyed by name."""
    return dict(SLIDES)
