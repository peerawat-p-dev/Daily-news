"""Fetch articles from RSS/Atom feeds.

feedparser docs: https://feedparser.readthedocs.io/
"""

import re
from datetime import UTC, datetime
from html import unescape

import feedparser
import requests

from digest.models import Article
from digest.sources.base import TIMEOUT, SourceError

# The feeds main.py reads. Add or remove URLs here.
FEEDS = [
    "https://feeds.arstechnica.com/arstechnica/technology-lab",
    "https://www.theverge.com/rss/index.xml",
]

# Some sites (e.g. The Verge) block the default "python-requests/x.y" User-Agent with 403.
HEADERS = {"User-Agent": "tech-digest/0.1"}

# Finds the src of an <img> tag: <img ... src="THIS" ...>
IMG_SRC = re.compile(r'<img[^>]+src="([^"]+)"', re.IGNORECASE)


def _entry_image(entry) -> str | None:
    """Return the entry's picture, or None. Feeds put pictures in different places."""
    # 1. <media:content> / <media:thumbnail> tags (Ars Technica uses these). content first:
    #    it's usually the bigger picture.
    for item in entry.get("media_content", []) + entry.get("media_thumbnail", []):
        is_image = item.get("medium") == "image" or item.get("type", "image").startswith("image")
        if item.get("url") and is_image:
            return item["url"]

    # 2. The first <img> inside the article's HTML (The Verge does this).
    html = "".join(part.get("value", "") for part in entry.get("content", []))
    html += entry.get("summary", "")
    match = IMG_SRC.search(html)
    if match:
        # unescape turns "&#038;" back into "&" (HTML hides some characters this way).
        return unescape(match.group(1))
    return None


def _parse_date(entry) -> datetime | None:
    """Turn feedparser's date (a time.struct_time in UTC) into a datetime, or None."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed is None:
        return None
    return datetime(*parsed[:6], tzinfo=UTC)


def fetch_feed(
    url: str,
    limit: int = 3,
    session: requests.Session | None = None,
) -> list[Article]:
    """Return up to `limit` articles from one RSS/Atom feed.

    Raises SourceError if the feed can't be downloaded or has no entries.
    """
    session = session or requests.Session()

    # Download with requests (not feedparser.parse(url)) so we get a timeout.
    try:
        response = session.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise SourceError(f"Could not fetch feed {url}: {exc}") from exc

    feed = feedparser.parse(response.content)

    # bozo = "feed is malformed". Only give up if there's nothing usable at all.
    if feed.bozo and not feed.entries:
        raise SourceError(f"Could not parse feed {url}: {feed.bozo_exception}")

    articles = []
    for entry in feed.entries[:limit]:
        link = entry.get("link")
        if not link:  # an article without a URL is useless to us -> skip it
            continue

        articles.append(
            Article(
                title=entry.get("title", "(no title)"),
                url=link,
                source="rss",
                # score: left at 0 — RSS feeds have no points/stars.
                author=entry.get("author"),  # None if the feed doesn't say
                published=_parse_date(entry),
                image_url=_entry_image(entry),
            )
        )

    return articles


if __name__ == "__main__":
    for article in fetch_feed(FEEDS[0]):
        print(f"- {article.title}\n  {article.url}\n  {article.author}, {article.published}")
