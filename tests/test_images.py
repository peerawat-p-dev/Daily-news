"""Tests for digest.images and the RSS picture finder. No test touches the network."""

import feedparser

from digest.images import add_images, github_image, image_from_html
from digest.models import Article
from digest.sources.rss import _entry_image

PAGE = "https://example.com/news/story"


# ---------- reading the picture tag from a page ----------


def test_finds_the_og_image():
    html = '<head><meta property="og:image" content="https://cdn.example.com/a.jpg"></head>'
    assert image_from_html(html, PAGE) == "https://cdn.example.com/a.jpg"


def test_uses_twitter_image_when_there_is_no_og_image():
    html = '<meta name="twitter:image" content="https://cdn.example.com/t.jpg">'
    assert image_from_html(html, PAGE) == "https://cdn.example.com/t.jpg"


def test_og_image_wins_over_twitter_image_whatever_the_order():
    html = (
        '<meta name="twitter:image" content="https://cdn.example.com/t.jpg">'
        '<meta property="og:image" content="https://cdn.example.com/og.jpg">'
    )
    assert image_from_html(html, PAGE) == "https://cdn.example.com/og.jpg"


def test_a_relative_address_becomes_a_full_one():
    html = '<meta property="og:image" content="/img/a.jpg">'
    assert image_from_html(html, PAGE) == "https://example.com/img/a.jpg"


def test_no_picture_tag_gives_none():
    assert image_from_html("<html><head><title>x</title></head></html>", PAGE) is None


def test_only_web_addresses_are_accepted():
    html = '<meta property="og:image" content="javascript:alert(1)">'
    assert image_from_html(html, PAGE) is None


def test_github_repo_picture_needs_no_download():
    assert (
        github_image("https://github.com/tiann/iDroid")
        == "https://opengraph.githubassets.com/1/tiann/iDroid"
    )


# ---------- add_images, with a fake "download" function ----------


def fake_fetch(pages):
    """Return a fetch function that serves `pages` (url -> html) and records each call."""
    calls = []

    def fetch(url):
        calls.append(url)
        return pages.get(url)

    fetch.calls = calls
    return fetch


def test_add_images_fills_in_pictures_and_keeps_the_order():
    articles = [
        Article(title="hn", url="https://a.com/1", source="hackernews"),
        Article(title="repo", url="https://github.com/o/r", source="github"),
        Article(title="rss", url="https://b.com/2", source="rss", image_url="https://b.com/p.jpg"),
        Article(title="none", url="https://c.com/3", source="hackernews"),
    ]
    fetch = fake_fetch({"https://a.com/1": '<meta property="og:image" content="/pic.png">'})

    result = add_images(articles, fetch)

    assert [a.title for a in result] == ["hn", "repo", "rss", "none"]
    assert [a.image_url for a in result] == [
        "https://a.com/pic.png",  # found in the page
        "https://opengraph.githubassets.com/1/o/r",  # GitHub: built, not downloaded
        "https://b.com/p.jpg",  # RSS already had one
        None,  # page has no picture -> placeholder
    ]
    # Only the two articles without a picture were downloaded.
    assert sorted(fetch.calls) == ["https://a.com/1", "https://c.com/3"]


def test_a_crash_while_finding_a_picture_only_loses_that_picture():
    def broken_fetch(url):
        raise RuntimeError("boom")

    article = Article(title="hn", url="https://a.com/1", source="hackernews")
    assert add_images([article], broken_fetch)[0].image_url is None


# ---------- RSS: pictures inside the feed ----------


def parse_one_entry(item_xml):
    feed = feedparser.parse(
        '<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/"><channel>'
        f"<item><title>t</title><link>https://e.com/1</link>{item_xml}</item>"
        "</channel></rss>"
    )
    return feed.entries[0]


def test_rss_picture_from_media_content():
    entry = parse_one_entry(
        '<media:content url="https://e.com/big.jpg" medium="image" type="image/jpeg"/>'
    )
    assert _entry_image(entry) == "https://e.com/big.jpg"


def test_rss_picture_from_an_img_in_the_text():
    entry = parse_one_entry(
        "<description>&lt;img src=&quot;https://e.com/p.jpg?a=1&amp;amp;b=2&quot;&gt;</description>"
    )
    assert _entry_image(entry) == "https://e.com/p.jpg?a=1&b=2"


def test_rss_entry_without_a_picture():
    assert _entry_image(parse_one_entry("<description>just text</description>")) is None
