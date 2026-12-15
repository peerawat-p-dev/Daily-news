"""Tests for digest.render. Run with: python -m pytest"""

from datetime import date

from digest.models import Article
from digest.pipeline import save
from digest.render import build_site, domain, render_archive, render_day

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


# ---------- render_archive and build_site ----------


def test_domain_drops_www_and_the_path():
    assert domain("https://www.theverge.com/2026/12/story") == "theverge.com"
    assert domain("https://github.com/a/b") == "github.com"


def test_archive_lists_days_by_month_newest_first():
    days = [
        (date(2026, 12, 2), [Article(title="Dec story", url="https://e.com/1", source="rss")]),
        (date(2026, 11, 30), []),
    ]
    html = render_archive(days)
    assert html.index("December 2026") < html.index("November 2026")
    assert 'href="2026-12-02.html"' in html
    assert "Dec story" in html  # the top story is shown as a teaser


def save_day(data_dir, day, *titles):
    articles = [Article(title=t, url=f"https://example.com/{t}", source="rss") for t in titles]
    save(articles, day, data_dir)


def test_build_site_writes_every_page(tmp_path):
    data, site = tmp_path / "data", tmp_path / "site"
    save_day(data, date(2026, 12, 13), "older-story")
    save_day(data, date(2026, 12, 14), "newer-story")

    index = build_site(data, site)

    assert index == site / "index.html"
    for name in ["index.html", "archive.html", "style.css", "2026-12-13.html", "2026-12-14.html"]:
        assert (site / name).exists(), name


def test_index_is_the_newest_day(tmp_path):
    data, site = tmp_path / "data", tmp_path / "site"
    save_day(data, date(2026, 12, 13), "older-story")
    save_day(data, date(2026, 12, 14), "newer-story")
    build_site(data, site)
    assert (site / "index.html").read_text(encoding="utf-8") == (
        site / "2026-12-14.html"
    ).read_text(encoding="utf-8")


def test_day_pages_link_to_the_days_around_them(tmp_path):
    data, site = tmp_path / "data", tmp_path / "site"
    for day in (13, 14, 15):
        save_day(data, date(2026, 12, day), f"story-{day}")
    build_site(data, site)

    middle = (site / "2026-12-14.html").read_text(encoding="utf-8")
    assert 'href="2026-12-13.html"' in middle  # older
    assert 'href="2026-12-15.html"' in middle  # newer

    newest = (site / "2026-12-15.html").read_text(encoding="utf-8")
    assert 'href="2026-12-16.html"' not in newest  # no day after the newest


def test_build_site_with_no_data_still_makes_a_front_page(tmp_path):
    build_site(tmp_path / "empty", tmp_path / "site")
    assert "Nothing collected yet." in (tmp_path / "site" / "index.html").read_text(
        encoding="utf-8"
    )


# ---------- the newspaper layout ----------


def story(n, source="rss", **extra):
    return Article(title=f"story-{n}", url=f"https://example.com/{n}", source=source, **extra)


def test_first_story_is_the_lead_and_the_rest_go_into_source_sections():
    articles = [story(1), story(2), story(3), story(4), story(5, "hackernews"), story(6, "github")]
    html = render_day(DAY, articles)

    assert html.index("story-1") < html.index("More top stories") < html.index("story-2")
    assert '<section class="section" id="hackernews">' in html
    assert '<section class="section" id="github">' in html
    assert 'id="rss"' not in html  # all 4 RSS stories are at the top, so no empty section
    assert html.index('id="hackernews"') < html.index("story-5")


def test_a_story_with_a_picture_shows_it():
    html = render_day(DAY, [story(1, image_url="https://cdn.example.com/p.jpg")])
    assert '<img src="https://cdn.example.com/p.jpg"' in html


def test_a_story_without_a_picture_shows_its_site_name_instead():
    html = render_day(DAY, [story(1)])
    assert "<img" not in html
    assert '<span class="media-fallback">example.com</span>' in html


def test_github_title_is_split_into_name_and_description():
    repo = Article(title="owner/repo: Does a thing", url="https://github.com/o/r", source="github")
    html = render_day(DAY, [repo])
    assert '<a href="https://github.com/o/r">owner/repo</a>' in html
    assert '<p class="deck">Does a thing</p>' in html


def test_each_section_explains_itself_in_one_sentence():
    articles = [story(1), story(2), story(3), story(4), story(5, "hackernews")]
    html = render_day(DAY, articles)
    assert "What programmers are reading and voting for today." in html
