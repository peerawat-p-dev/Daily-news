"""Command-line entry point: `python -m digest.main` or just `digest`."""

import logging
import os
import sys

from digest.models import Article
from digest.sources.base import SourceError
from digest.sources.github import fetch_trending_repos
from digest.sources.hackernews import fetch_top_stories


def print_section(name: str, articles: list[Article]) -> None:
    """Print a heading, then one numbered line per article."""
    print(f"\n== {name} ==")
    for rank, article in enumerate(articles, start=1):
        extra = f"{article.score} pts"
        if article.comments is not None:  # GitHub repos have no comments
            extra += f", {article.comments} comments"
        print(f"{rank:>2}. {article.title}  ({extra})")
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

    print_section("Hacker News", hn)
    print_section("GitHub", gh)

    # Fail only if EVERY source failed (an empty list counts as False).
    if not hn and not gh:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
