"""Find a picture for every article.

Most websites name a "preview picture" in their HTML, for chat apps and social media:
    <meta property="og:image" content="https://site.com/picture.jpg">
We read that tag. It's the same picture you see when you paste a link into a chat.
"""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import requests

from digest.models import Article

logger = logging.getLogger(__name__)

# Some sites only answer browsers, so we say we're a browser-like link previewer.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; tech-digest/0.1)"}
TIMEOUT = 5  # seconds: a picture isn't worth a long wait
MAX_BYTES = 300_000  # the tags are near the top of the page, so stop reading after this
WORKERS = 8  # how many pages to download at the same time

# The tags to look for, best first.
IMAGE_TAGS = ("og:image", "og:image:url", "og:image:secure_url", "twitter:image")

Fetch = Callable[[str], str | None]  # a function: page URL -> its HTML, or None


class _MetaTagParser(HTMLParser):
    """Collect the picture tags while Python's built-in HTML parser reads a page."""

    def __init__(self) -> None:
        super().__init__()
        self.found: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        attributes = dict(attrs)
        # og: tags use property="...", twitter: tags use name="..."
        name = (attributes.get("property") or attributes.get("name") or "").lower()
        content = attributes.get("content")
        if name in IMAGE_TAGS and content:
            self.found.setdefault(name, content)  # keep the first one of each


def image_from_html(html: str, page_url: str) -> str | None:
    """Return the page's preview picture as a full URL, or None."""
    parser = _MetaTagParser()
    parser.feed(html)
    for name in IMAGE_TAGS:
        if name in parser.found:
            # Some sites write "/img/a.jpg"; urljoin makes it "https://site.com/img/a.jpg".
            url = urljoin(page_url, parser.found[name].strip())
            # Only real web addresses. Never "javascript:..." or "data:..." in our page.
            if urlsplit(url).scheme in ("http", "https"):
                return url
    return None


def github_image(repo_url: str) -> str | None:
    """GitHub makes a preview card for every repo at a fixed address, so no download needed."""
    parts = urlsplit(repo_url).path.strip("/").split("/")
    if len(parts) < 2:
        return None
    owner, repo = parts[0], parts[1]
    return f"https://opengraph.githubassets.com/1/{owner}/{repo}"


def fetch_html(url: str) -> str | None:
    """Download the start of a web page. Return None if it fails or isn't HTML."""
    try:
        # stream=True: don't download everything at once, so we can stop early.
        with requests.get(url, headers=HEADERS, timeout=TIMEOUT, stream=True) as response:
            response.raise_for_status()
            if "html" not in response.headers.get("Content-Type", ""):
                return None  # e.g. a PDF link
            data = b""
            for chunk in response.iter_content(chunk_size=16_384):
                data += chunk
                if len(data) >= MAX_BYTES:
                    break
            return data.decode(response.encoding or "utf-8", errors="replace")
    except requests.RequestException as exc:
        logger.info("No picture for %s: %s", url, exc)
        return None


def find_image(article: Article, fetch: Fetch = fetch_html) -> str | None:
    """Return a picture URL for one article, or None."""
    if article.image_url:  # the source already gave us one (RSS)
        return article.image_url
    if article.source == "github":
        return github_image(article.url)
    html = fetch(article.url)
    return image_from_html(html, article.url) if html else None


def add_images(articles: list[Article], fetch: Fetch = fetch_html) -> list[Article]:
    """Return the same articles, each with image_url filled in where a picture was found.

    Pages are downloaded in parallel, so 30 articles take seconds instead of a minute.
    A picture is only nice to have: any failure just means "no picture".
    """

    def safe_find(article: Article) -> str | None:
        try:
            return find_image(article, fetch)
        except Exception:  # broken HTML, odd URLs... never let a picture stop the digest
            logger.exception("Error while finding a picture for %s", article.url)
            return None

    # Threads: while one download waits for the network, the others keep going.
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        images = list(pool.map(safe_find, articles))  # map keeps the original order

    # Article is frozen, so replace() makes a copy with one field changed.
    return [
        replace(article, image_url=image) for article, image in zip(articles, images, strict=True)
    ]
