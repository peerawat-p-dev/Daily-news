"""Fetch top stories from the official Hacker News API.

API docs: https://github.com/HackerNews/API
"""

import logging
from datetime import UTC, datetime

import requests

from digest.models import Article
from digest.sources.base import SourceError, get_json

BASE_URL = "https://hacker-news.firebaseio.com/v0"

log = logging.getLogger(__name__)


def fetch_top_stories(limit: int = 10, session: requests.Session | None = None) -> list[Article]:
    """Return up to `limit` top HN stories as Article objects.

    Raises SourceError if the story list itself can't be fetched.
    Individual items that fail or aren't real stories are skipped.
    """
    session = session or requests.Session()

    # Hop 1: list of ~500 story IDs, best first.
    try:
        ids = get_json(session, f"{BASE_URL}/topstories.json")
    except requests.RequestException as exc:
        raise SourceError(f"Could not fetch Hacker News top stories: {exc}") from exc

    # Hop 2: one request per ID, until we have enough good stories.
    stories = []
    for story_id in ids:
        if len(stories) >= limit:
            break

        try:
            item = get_json(session, f"{BASE_URL}/item/{story_id}.json")
        except requests.RequestException as exc:
            log.warning("Skipping HN item %s: %s", story_id, exc)
            continue

        if not item or item.get("type") != "story" or item.get("dead") or item.get("deleted"):
            continue

        discussion = f"https://news.ycombinator.com/item?id={item['id']}"
        stories.append(
            Article(
                title=item.get("title", "(untitled)"),
                # "Ask HN" posts have no url — link to the discussion instead.
                url=item.get("url") or discussion,
                source="hackernews",
                score=item.get("score", 0),
                author=item.get("by"),
                comments=item.get("descendants", 0),
                # HN gives time as a Unix timestamp (seconds since 1970) — convert it.
                published=datetime.fromtimestamp(item["time"], tz=UTC) if "time" in item else None,
                discussion_url=discussion,
            )
        )

    return stories
