"""Tests for digest.render. Run with: python -m pytest"""

from datetime import date

from digest.models import Article
from digest.render import render_day

DAY = date(2026, 12, 14)


def test_page_shows_the_date_and_every_article():
    articles = [
        Article(title="First story", url="https://example.com/1", source="hackernews"),
        Article(title="Second story", url="https://example.com/2", source="rss"),
    ]
    html = render_day(DAY, articles)

    assert "Monday, 14 December 2026" in html
    assert '<a href="https://example.com/1">First story</a>' in html
    assert '<a href="https://example.com/2">Second story</a>' in html


def test_articles_keep_their_order():
    articles = [
        Article(title="aaa-first", url="https://example.com/1", source="rss"),
        Article(title="zzz-second", url="https://example.com/2", source="rss"),
    ]
    html = render_day(DAY, articles)
    assert html.index("aaa-first") < html.index("zzz-second")


def test_score_and_comments_link_are_shown_when_known():
    article = Article(
        title="Story",
        url="https://example.com/1",
        source="hackernews",
        score=250,
        comments=42,
        discussion_url="https://news.ycombinator.com/item?id=1",
    )
    html = render_day(DAY, [article])
    assert "250 points" in html
    assert '<a href="https://news.ycombinator.com/item?id=1">42 comments</a>' in html


def test_github_score_is_called_stars():
    article = Article(title="repo", url="https://github.com/a/b", source="github", score=900)
    assert "900 stars" in render_day(DAY, [article])


def test_rss_article_has_no_score_or_comments():
    article = Article(title="News", url="https://example.com/1", source="rss")
    html = render_day(DAY, [article])
    assert "points" not in html
    assert "comments" not in html


def test_html_in_a_title_is_shown_as_text_not_run():
    article = Article(title="<script>alert(1)</script>", url="https://example.com/1", source="rss")
    html = render_day(DAY, [article])
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_a_day_with_no_articles_says_so():
    assert "No articles for this day." in render_day(DAY, [])
