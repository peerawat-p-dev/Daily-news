"""Command-line entry point: `python -m digest.main` or just `digest`."""

import logging
import os
import sys
from datetime import datetime, timedelta, timezone

from digest.images import add_images
from digest.models import Article
from digest.pipeline import dedupe, rank, save
from digest.render import build_site
from digest.sources.base import SourceError
from digest.sources.github import fetch_trending_repos
from digest.sources.hackernews import fetch_top_stories
from digest.sources.rss import FEEDS, fetch_feed

# A fixed +7 offset: Thailand has no daylight saving, and this needs no tzdata on Windows.
THAILAND = timezone(timedelta(hours=7))


def print_section(name: str, articles: list[Article]) -> None:
    """Print a heading, then one numbered line per article."""
    print(f"\n== {name} ==")
    for number, article in enumerate(articles, start=1):
        # Collect only the details this article actually has.
        parts = []
        if article.score > 0:  # RSS articles have no score (always 0)
            parts.append(f"{article.score} pts")
        if article.comments is not None:  # GitHub repos and RSS have no comments
            parts.append(f"{article.comments} comments")

        line = f"{number:>2}. {article.title}"
        if parts:  # an empty list counts as False -> no "()" for RSS
            line += f"  ({', '.join(parts)})"
        print(line)
        print(f"    {article.url}")


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    # Each source gets its OWN try/except, so one failure can't stop the others.

    # --- Hacker News ---
    hn = []  # empty first, so `hn` exists even if the fetch fails
    try:
        hn = fetch_top_stories(limit=10)  # HN needs no token
    except SourceError as exc:
        print(f"Warning: {exc}", file=sys.stderr)

    # --- GitHub ---
    gh = []
    token = os.environ.get("GITHUB_TOKEN")  # None when not set (no KeyError crash)
    try:
        gh = fetch_trending_repos(limit=10, token=token)
    except SourceError as exc:
        print(f"Warning: {exc}", file=sys.stderr)

    # --- RSS ---
    # One try/except PER FEED: one blocked site shouldn't drop the other feeds.
    rss = []
    for url in FEEDS:
        try:
            rss.extend(fetch_feed(url, limit=5))
        except SourceError as exc:
            print(f"Warning: {exc}", file=sys.stderr)

    print_section("Hacker News", hn)
    print_section("GitHub", gh)
    print_section("RSS", rss)

    # Fail only if EVERY source failed (an empty list counts as False).
    if not hn and not gh and not rss:
        return 1

    # --- Pipeline: merge -> remove duplicates -> rank -> save ---
    # The order matters: dedupe first, so the same story can't take two places in the ranking.
    articles = rank(dedupe(hn + gh + rss))
    articles = add_images(articles)  # downloads pages in parallel, so it takes a few seconds
    # Use the Thailand date, so the file name is the same on your PC and on GitHub's servers,
    # and so an early-morning run (still yesterday in UTC) gets today's date.
    today = datetime.now(THAILAND).date()
    path = save(articles, today)
    print(f"\nSaved {len(articles)} articles to {path}")

    # --- Website: rebuild every page from all saved days in data/ ---
    index = build_site()
    print(f"Built the website: open {index.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
