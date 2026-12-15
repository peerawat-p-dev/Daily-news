"""Turn the raw articles from every source into one clean daily list.

Step 1: normalize URLs, so the same link written two ways matches.
Step 2: dedupe, so a story found by two sources appears only once.
Step 3: rank, so the best of every source is near the top.
Step 4: save the list to data/YYYY-MM-DD.json (and load it back later).
"""

import json
from dataclasses import asdict
from datetime import UTC, date, datetime
from itertools import zip_longest
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from digest.models import Article

# Query parameters that only track where a click came from. They never change the page.
TRACKING_PARAMS = {"fbclid", "gclid", "igshid", "mc_cid", "mc_eid", "ref"}

# Stands in for a missing date when sorting, so undated articles count as the oldest.
OLDEST = datetime.min.replace(tzinfo=UTC)


def _is_tracking(name: str) -> bool:
    """True for utm_source, utm_medium, ... and everything in TRACKING_PARAMS."""
    name = name.lower()
    return name.startswith("utm_") or name in TRACKING_PARAMS


def normalize_url(url: str) -> str:
    """Return a standard form of `url`, used only to COMPARE links.

    Keep showing readers the original article.url: a few sites only work
    with "www." or a trailing slash, so the normalized form might not open.
    """
    try:
        parts = urlsplit(url.strip())
        port = parts.port  # raises ValueError if the port isn't a valid number
    except ValueError:
        return url  # broken URL: leave it alone rather than crash the whole digest

    # .hostname is already lowercase, and is None when the URL has no host.
    host = (parts.hostname or "").removeprefix("www.")
    if port not in (None, 80, 443):  # 80 and 443 are the defaults, so they add nothing
        host = f"{host}:{port}"

    # Only the host ignores upper/lower case. Paths can be case-sensitive, so keep them.
    path = parts.path.rstrip("/")

    # Split "a=1&b=2" into pairs, drop the tracking ones, and sort so order doesn't matter.
    pairs = parse_qsl(parts.query, keep_blank_values=True)
    query = urlencode(sorted((k, v) for k, v in pairs if not _is_tracking(k)))

    # http and https count as the same page. The last "" drops the #fragment.
    scheme = "https" if parts.scheme in ("http", "https") else parts.scheme
    return urlunsplit((scheme, host, path, query, ""))


def _detail_count(article: Article) -> int:
    """Count how many optional details this article has (0 to 5)."""
    details = [
        article.score > 0,
        article.author is not None,
        article.comments is not None,
        article.published is not None,
        article.discussion_url is not None,
    ]
    return sum(details)  # True counts as 1, False as 0


def dedupe(articles: list[Article]) -> list[Article]:
    """Keep one article per page: the one with the most details.

    On a tie, the first one wins. The order of the list is kept.
    """
    best: dict[str, Article] = {}  # normalized URL -> best article seen so far
    for article in articles:
        key = normalize_url(article.url)
        # ">" and not ">=", so a tie keeps the article we already have.
        if key not in best or _detail_count(article) > _detail_count(best[key]):
            best[key] = article
    return list(best.values())


def _rank_key(article: Article) -> tuple[int, datetime]:
    """What to sort by: score first, then date (which decides when scores are equal)."""
    return (article.score, article.published or OLDEST)


def rank(articles: list[Article]) -> list[Article]:
    """Sort each source on its own, then take turns: best of each, second best of each, ...

    Scores are only compared inside one source, because GitHub stars and HN
    points aren't the same unit. RSS has no scores, so it ends up newest first.
    Sources take turns in the order they first appear in `articles`.
    """
    by_source: dict[str, list[Article]] = {}  # "rss" -> every RSS article, and so on
    for article in articles:
        by_source.setdefault(article.source, []).append(article)

    for group in by_source.values():
        group.sort(key=_rank_key, reverse=True)  # reverse: highest score / newest first

    # Each round holds one article per source, or None for a source that has run out.
    rounds = zip_longest(*by_source.values())
    return [article for one_round in rounds for article in one_round if article is not None]


def _to_dict(article: Article) -> dict:
    """Turn an Article into plain values that JSON can store."""
    data = asdict(article)
    if article.published is not None:
        data["published"] = article.published.isoformat()  # JSON has no date type, so use text
    return data


def save(articles: list[Article], day: date, data_dir: Path = Path("data")) -> Path:
    """Write the articles to data_dir/YYYY-MM-DD.json and return that path.

    Running twice on the same day replaces that day's file.
    """
    data_dir.mkdir(parents=True, exist_ok=True)  # exist_ok: fine if it's already there
    path = data_dir / f"{day.isoformat()}.json"

    content = {
        "date": day.isoformat(),
        "articles": [_to_dict(article) for article in articles],
    }
    # ensure_ascii=False keeps characters like "é" readable instead of "\u00e9".
    text = json.dumps(content, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def _from_dict(data: dict) -> Article:
    """Turn one saved dict back into an Article (the reverse of _to_dict)."""
    data = dict(data)  # a copy, so we don't change the dict we were given
    if data.get("published") is not None:
        data["published"] = datetime.fromisoformat(data["published"])  # text -> datetime
    return Article(**data)  # ** passes each key as a keyword: title=..., url=..., ...


def load(path: Path) -> tuple[date, list[Article]]:
    """Read a file written by save() and return its day and its articles."""
    content = json.loads(path.read_text(encoding="utf-8"))
    day = date.fromisoformat(content["date"])
    articles = [_from_dict(item) for item in content["articles"]]
    return day, articles
