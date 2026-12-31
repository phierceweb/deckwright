"""The one place deckwright reaches the network: https, one request at a time.

Only the two libraries and the addresses they list are asked, and nothing is sent but the words
searched for and deckwright's own name.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pw_foundation.utils.env import resolve_positive_int
from pw_foundation.utils.throttle import Throttle

from deckwright.errors import PictureSourceError
from deckwright.pictures.candidate import said
from deckwright.utils.version import installed_version

_CONTACT = "https://github.com/phierceweb/deckwright"
_TIMEOUT_ENV_VAR, _TIMEOUT_S_DEFAULT = "DECKWRIGHT_PICTURES_TIMEOUT_S", 30
_MAX_MB_ENV_VAR, _MAX_MB_DEFAULT = "DECKWRIGHT_PICTURES_MAX_MB", 25
_MB = 1_000_000
_PACE_S = 0.5
# What an address may hold as it is; `%` is here because one already quoted stays so.
_IN_AN_ADDRESS = "%/:=&?~#+!$,;'@()*[]"


class _HttpsRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _refuse_unless_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_open = build_opener(_HttpsRedirects).open


@dataclass(frozen=True)
class Answer:
    """What a host sent back; ``headers`` by their names in lower case."""

    data: bytes
    headers: Mapping[str, str]


@dataclass
class Web:
    """One command's requests, and every host they went to."""

    hosts: list[str] = field(default_factory=list)
    _pace: Throttle = field(default_factory=lambda: Throttle(min_interval_s=_PACE_S))

    def get(self, address: str, params: Mapping[str, Any] | None = None) -> Answer:
        """What ``address`` answers.

        Raises:
            PictureSourceError: it is not https, cannot be reached, answers with an error (its
                number is the context's ``status``) or sends more than the largest download.
        """
        _refuse_unless_https(address)
        if params:
            address = f"{address}?{urlencode(params)}"
        host = self._called(address)
        ceiling = resolve_positive_int(None, _MAX_MB_ENV_VAR, default=_MAX_MB_DEFAULT)
        timeout = resolve_positive_int(None, _TIMEOUT_ENV_VAR, default=_TIMEOUT_S_DEFAULT)
        asked = Request(
            quote(address, safe=_IN_AN_ADDRESS),
            headers={"User-Agent": f"deckwright/{installed_version()} ({_CONTACT})"},
        )
        self._pace.acquire()
        try:
            with _open(asked, timeout=timeout) as answer:
                self._called(answer.geturl())
                data = answer.read(ceiling * _MB + 1)
                headers = {name.lower(): value for name, value in answer.headers.items()}
        except HTTPError as e:
            raise PictureSourceError(
                f"{host} answered {e.code}", context={"host": host, "status": e.code}
            ) from None
        except (OSError, HTTPException) as e:
            why = said(str(e.reason if isinstance(e, URLError) else e)) or type(e).__name__
            raise PictureSourceError(
                f"{host} could not be reached: {why}", context={"host": host}
            ) from None
        if len(data) > ceiling * _MB:
            raise PictureSourceError(
                f"{host} sent more than {ceiling} MB, the largest download "
                f"({_MAX_MB_ENV_VAR} sets it)",
                context={"host": host},
            )
        return Answer(data, headers)

    def json(self, address: str, params: Mapping[str, Any]) -> tuple[dict, Mapping[str, str]]:
        """The JSON object ``address`` answers with, and its headers.

        Raises:
            PictureSourceError: as :meth:`get`, or the answer is not a JSON object.
        """
        answer = self.get(address, params)
        try:
            read = json.loads(answer.data)
        except (ValueError, RecursionError):
            read = None
        if not isinstance(read, dict):
            host = urlsplit(address).hostname
            raise PictureSourceError(
                f"{host} answered with something other than a list of pictures",
                context={"host": host},
            )
        return read, answer.headers

    def _called(self, address: str) -> str:
        host = urlsplit(address).hostname or address
        if host not in self.hosts:
            self.hosts.append(host)
        return host


def _refuse_unless_https(address: str) -> None:
    if not address.lower().startswith("https://"):
        raise PictureSourceError(f"{address[:80]!r} is not an https address, so it is not fetched")
