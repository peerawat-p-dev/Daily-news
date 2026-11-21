"""Shared helpers used by every source (hackernews, github, rss, ...)."""

import requests

TIMEOUT = 10  # seconds; requests waits forever by default


class SourceError(Exception):
    """Raised when a source can't be fetched at all (not for one bad item)."""


def get_json(
    session: requests.Session,
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
):
    """GET a URL and return parsed JSON. Raises requests.RequestException on any failure."""
    response = session.get(url, params=params, headers=headers, timeout=TIMEOUT)
    response.raise_for_status()  # turn 4xx/5xx into an exception
    return response.json()
