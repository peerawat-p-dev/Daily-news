"""Tests for digest.pipeline. Run with: python -m pytest"""

import json
from datetime import UTC, date, datetime

import pytest

from digest.models import Article
from digest.pipeline import dedupe, load, normalize_url, rank, save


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


DAY = date(2026, 12, 14)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


# tmp_path is a pytest fixture: a new empty folder for each test, so we never touch data/.
def test_save_writes_the_articles_to_a_file_named_after_the_day(tmp_path):
    article = make(
        "story", "hackernews", score=300, published=datetime(2026, 12, 14, 8, 30, tzinfo=UTC)
    )
    path = save([article], DAY, tmp_path)

    assert path == tmp_path / "2026-12-14.json"
    assert read_json(path) == {
        "date": "2026-12-14",
        "articles": [
            {
                "title": "story",
                "url": "https://example.com/story",
                "source": "hackernews",
                "score": 300,
                "author": None,
                "comments": None,
                "published": "2026-12-14T08:30:00+00:00",
                "discussion_url": None,
                "image_url": None,
                "summary": None,
            }
        ],
    }


def test_save_keeps_the_order_and_handles_missing_dates(tmp_path):
    path = save([make("b", "rss"), make("a", "rss")], DAY, tmp_path)
    saved = read_json(path)["articles"]
    assert [item["title"] for item in saved] == ["b", "a"]
    assert saved[0]["published"] is None


def test_save_creates_the_folder_if_it_is_missing(tmp_path):
    path = save([], DAY, tmp_path / "new" / "data")
    assert read_json(path)["articles"] == []


def test_save_twice_on_the_same_day_replaces_the_file(tmp_path):
    save([make("morning", "rss")], DAY, tmp_path)
    path = save([make("evening", "rss")], DAY, tmp_path)
    assert [item["title"] for item in read_json(path)["articles"]] == ["evening"]


def test_save_keeps_non_english_text_readable(tmp_path):
    title = "CafÃ© à¸‚à¹ˆà¸²à¸§"  # "CafÃ©" and the Thai word for "news"
    path = save([make(title, "rss")], DAY, tmp_path)
    assert title in path.read_text(encoding="utf-8")


# load() is the reverse of save(): what goes in must come back out the same.
def test_load_gives_back_what_save_wrote(tmp_path):
    articles = [
        make("a", "hackernews", score=5, published=datetime(2026, 12, 14, 8, 30, tzinfo=UTC)),
        make("b", "rss"),  # no published date
    ]
    path = save(articles, DAY, tmp_path)

    day, loaded = load(path)

    assert day == DAY
    assert loaded == articles  # dataclasses compare field by field


def test_load_turns_dates_back_into_datetimes(tmp_path):
    published = datetime(2026, 12, 14, 8, 30, tzinfo=UTC)
    path = save([make("a", "rss", published=published)], DAY, tmp_path)
    _, loaded = load(path)  # _ means "I don't need this value"
    assert isinstance(loaded[0].published, datetime)


def test_load_a_day_with_no_articles(tmp_path):
    path = save([], DAY, tmp_path)
    assert load(path) == (DAY, [])
