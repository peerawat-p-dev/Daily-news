"""Shared data types used by every source (Hacker News, GitHub, RSS, ...)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Article:
    """One news item, no matter which website it came from.

    frozen=True means an Article can't be changed after it's created.
    That makes it safe to pass around, and lets us put Articles in a set
    (useful later for removing duplicates).
    """

    # Required: every source has these.
    title: str
    url: str
    source: str  # where it came from: "hackernews", "github", "rss", ...

    # Optional: not every source has these, so they have default values.
    score: int = 0  # HN points, GitHub stars, ... (0 if the source has none)
    author: str | None = None  # None = "we don't know"
    comments: int | None = None
    published: datetime | None = None
    discussion_url: str | None = None  # e.g. the HN comments page
    image_url: str | None = None  # a picture for the story (None = show a placeholder)
    summary: str | None = None  # one or two sentences about the story (None = no summary yet)
