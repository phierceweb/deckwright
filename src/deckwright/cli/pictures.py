"""The `pictures` sub-app: find a public-domain picture, and take one with its record."""

from __future__ import annotations

import re
from pathlib import Path
from textwrap import shorten

import typer

from pw_foundation.exceptions import InvalidInputError

from deckwright.cli._app import app
from deckwright.compile.scaffold import scalar

pictures_app = typer.Typer(
    help="Public-domain and CC0 pictures from Wikimedia Commons and Openverse: find, take."
)
app.add_typer(pictures_app, name="pictures")


@pictures_app.command("find")
def pictures_find(
    words: str = typer.Argument(..., help="What to search for, sent as typed."),
    deck: Path | None = typer.Option(
        None, "--deck", "-d", help="The .deck.yaml they are for: the list goes in its output."
    ),
    to: Path | None = typer.Option(None, "--to", help="A folder for the list, with no deck."),
    again: bool = typer.Option(False, "--again", help="Search anew, not from the saved list."),
) -> None:
    """Search two open libraries, and save a numbered sheet of what they list.

    Needs a network. Only the words go out; the licence shown is the one the library states.
    """
    from deckwright.pictures import find, searches_left
    from deckwright.pictures.sheet import NOTICE

    found = find(words, deck=deck, to=to, again=again)
    listing = found.listing
    if found.hosts:
        typer.echo(f"called {', '.join(found.hosts)}")
    else:
        typer.echo(f"the list saved on {listing.searched} — --again searches anew")
    for note in listing.notes:
        typer.echo(note)
    left = searches_left()
    if left is not None:
        typer.echo(f"Openverse searches left today: {left}")
    if not listing.candidates:
        typer.echo(f"no public-domain or CC0 picture large enough for {words!r}")
        raise typer.Exit(1)
    typer.echo(str(found.folder / "sheet.jpg"))
    for n, it in enumerate(listing.candidates, 1):
        by = f" — {it.author}" if it.author else ""
        title = shorten(it.title, 60, placeholder=" …")
        typer.echo(f"{n:>2}  {it.width} x {it.height}  {it.licence}  {title}{by}  {it.page}")
    typer.echo(NOTICE)


@pictures_app.command("take")
def pictures_take(
    folder: Path = typer.Argument(..., help="The folder `pictures find` made."),
    number: int = typer.Argument(..., help="The picture's number on the sheet."),
    name: str | None = typer.Option(
        None, "--as", help="Its file name, with no suffix. Default: the words and the number."
    ),
    least: str = typer.Option("1280x720", "--min", help="The smallest file to accept."),
    to: Path | None = typer.Option(
        None, "--to", help="A folder to save it in. Default: beside the deck it was found for."
    ),
) -> None:
    """Download one picture, measure it, and save it beside the deck with its record."""
    from deckwright.pictures import take

    taken = take(folder, number, name=name, to=to, least=_size(least))
    it = taken.candidate
    typer.echo(
        f"{taken.picture}: listed {it.width} x {it.height}, served "
        f"{taken.served[0]} x {taken.served[1]}, saved {taken.saved[0]} x {taken.saved[1]}"
    )
    typer.echo(f"{taken.records}: {it.licence}, {it.page}")
    typer.echo(f"\nimage:\n  src: {scalar(taken.picture.name)}\n  alt:   # what it shows")
    typer.echo("\nits credit, for an 'over:' line or a 'prose' caption:")
    typer.echo(f"  {scalar(taken.credit)}")


def _size(text: str) -> tuple[int, int]:
    match = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", text)
    if match is None:
        raise InvalidInputError(f"--min is a width and a height such as 1280x720, got {text!r}")
    return int(match[1]), int(match[2])
