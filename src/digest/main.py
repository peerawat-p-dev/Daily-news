"""Command-line entry point: `python -m digest.main` or just `digest`."""

import logging
import sys

from digest.sources.hackernews import SourceError, fetch_top_stories


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    try:
        stories = fetch_top_stories(limit=10)
    except SourceError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for rank, story in enumerate(stories, start=1):
        print(f"{rank:>2}. {story['title']}  ({story['score']} pts, {story['comments']} comments)")
        print(f"    {story['url']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
