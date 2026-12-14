"""Tests for digest.pipeline. Run with: python -m pytest"""

from datetime import UTC, datetime

import pytest

from digest.models import Article
from digest.pipeline import dedupe, normalize_url, rank


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/a",
        "http://example.com/a",
        "https://www.example.com/a",
        "https://EXAMPLE.com/a",
        "https://example.com:443/a",
        "https://example.com/a/",
        "https://example.com/a#comments",
        "https://example.com/a?utm_source=rss&utm_medium=feed",
        "https://example.com/a?fbclid=123",
        "https://example.com/a?ref=homepage",
    ],
)
def test_same_page_gets_same_url(url):
    assert normalize_url(url) == "https://example.com/a"


def test_keeps_params_that_choose_the_page():
    # Every HN discussion has the same path; only ?id= tells them apart.
    first = normalize_url("https://news.ycombinator.com/item?id=1")
    second = normalize_url("https://news.ycombinator.com/item?id=2")
    assert first != second


def test_param_order_does_not_matter():
    assert normalize_url("https://example.com/?b=2&a=1") == normalize_url(
        "https://example.com/?a=1&b=2"
    )


def test_path_keeps_its_case():
    assert normalize_url("https://youtu.be/AbC") != normalize_url("https://youtu.be/abc")


def test_broken_url_is_returned_unchanged():
    assert normalize_url("https://example.com:abc/a") == "https://example.com:abc/a"


def test_dedupe_keeps_the_article_with_more_details():
    rss = Article(title="Story", url="https://www.example.com/a/?utm_source=rss", source="rss")
    hn = Article(
        title="Story", url="https://example.com/a", source="hackernews", score=100, comments=20
    )
    # Try both orders: the answer must not depend on which source came first.
    assert dedupe([rss, hn]) == [hn]
    assert dedupe([hn, rss]) == [hn]


def test_dedupe_keeps_the_first_article_on_a_tie():
    first = Article(title="First", url="https://example.com/a", source="rss")
    second = Article(title="Second", url="https://example.com/a", source="rss")
    assert dedupe([first, second]) == [first]


def test_dedupe_keeps_different_articles_in_order():
    a = Article(title="A", url="https://example.com/a", source="rss")
    b = Article(title="B", url="https://example.com/b", source="rss")
    better_a = Article(title="A", url="https://example.com/a", source="hackernews", score=5)
    # better_a replaces a, but stays in a's place at the front.
    assert dedupe([a, b, better_a]) == [better_a, b]


def test_dedupe_empty_list():
    assert dedupe([]) == []


def make(title, source, score=0, published=None):
    """Build a short test article. The title doubles as its unique URL."""
    return Article(
        title=title,
        url=f"https://example.com/{title}",
        source=source,
        score=score,
        published=published,
    )


def titles(articles):
    return [article.title for article in articles]


def test_rank_sorts_by_score_and_takes_turns():
    articles = [
        make("hn-low", "hackernews", score=10),
        make("hn-high", "hackernews", score=300),
        make("gh-low", "github", score=1000),
        make("gh-high", "github", score=5000),
    ]
    # hn-high beats gh-low despite its smaller number: scores never cross sources.
    assert titles(rank(articles)) == ["hn-high", "gh-high", "hn-low", "gh-low"]


def test_rank_puts_newest_first_when_there_are_no_scores():
    articles = [
        make("undated", "rss"),
        make("old", "rss", published=datetime(2026, 12, 1, tzinfo=UTC)),
        make("new", "rss", published=datetime(2026, 12, 14, tzinfo=UTC)),
    ]
    assert titles(rank(articles)) == ["new", "old", "undated"]


def test_rank_keeps_every_article_when_one_source_is_longer():
    articles = [
        make("hn-1", "hackernews", score=3),
        make("hn-2", "hackernews", score=2),
        make("hn-3", "hackernews", score=1),
        make("rss-1", "rss"),
    ]
    assert titles(rank(articles)) == ["hn-1", "rss-1", "hn-2", "hn-3"]


def test_rank_empty_list():
    assert rank([]) == []
