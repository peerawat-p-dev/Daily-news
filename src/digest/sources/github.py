"""Fetch new, fast-rising repositories from the GitHub Search API.

API docs: https://docs.github.com/en/rest/search/search#search-repositories
"""

from datetime import UTC, datetime, timedelta

import requests

from digest.models import Article
from digest.sources.base import SourceError, get_json

SEARCH_URL = "https://api.github.com/search/repositories"


def fetch_trending_repos(
    limit: int = 10,
    days: int = 7,
    token: str | None = None,
    session: requests.Session | None = None,
) -> list[Article]:
    """Return up to `limit` repos created in the last `days` days, most stars first.

    Pass `token` to get a higher rate limit (search: 10/min without, 30/min with).
    Raises SourceError if the search request fails.
    """
    session = session or requests.Session()

    # "Created after this date" -> e.g. "2026-11-14"
    since = (datetime.now(UTC) - timedelta(days=days)).date().isoformat()
    params = {
        "q": f"created:>{since}",
        "sort": "stars",
        "order": "desc",
        "per_page": limit,  # GitHub returns at most `limit` repos, so no need to count
    }

    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # One request is enough: the search result already holds every field we need.
    try:
        data = get_json(session, SEARCH_URL, params=params, headers=headers)
    except requests.RequestException as exc:
        raise SourceError(f"Could not fetch GitHub trending repos: {exc}") from exc

    repos = []
    for repo in data.get("items", []):
        # description can be None -> show only the name in that case.
        title = repo["full_name"]
        if repo.get("description"):
            title = f"{title}: {repo['description']}"

        repos.append(
            Article(
                title=title,
                url=repo["html_url"],
                source="github",
                score=repo.get("stargazers_count", 0),
                author=repo["owner"]["login"],
                # comments: left as None — repos don't have comments.
                # created_at is ISO 8601 text like "2026-11-15T08:12:33Z".
                published=datetime.fromisoformat(repo["created_at"]),
            )
        )

    return repos
