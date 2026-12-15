"""Turn the saved days in data/ into a static website in site/, using Jinja2 templates."""

import shutil
from datetime import date
from itertools import groupby
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape

from digest.models import Article
from digest.pipeline import load

# This file is src/digest/render.py, so going up 3 levels reaches the project folder.
PROJECT_DIR = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = PROJECT_DIR / "templates"
STATIC_DIR = PROJECT_DIR / "static"

# How each source is shown to readers.
SOURCE_NAMES = {"hackernews": "Hacker News", "github": "GitHub", "rss": "RSS"}

Day = tuple[date, list[Article]]  # a type alias: one day and its articles, as load() returns


def domain(url: str) -> str:
    """Return the site name of a link, e.g. "https://www.theverge.com/x" -> "theverge.com"."""
    host = urlsplit(url).hostname or ""
    return host.removeprefix("www.")


# One Environment holds the settings and finds the templates. Make it once, reuse it.
env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    # Autoescape turns "<" into "&lt;" etc., so a title like "<script>" shows as text
    # instead of running as code in the reader's browser.
    autoescape=select_autoescape(),
    # Remove the blank lines that {% if %} / {% for %} lines would leave in the HTML.
    trim_blocks=True,
    lstrip_blocks=True,
)
env.filters["domain"] = domain  # lets templates write {{ article.url | domain }}
env.globals["source_names"] = SOURCE_NAMES  # available in every template


def render_day(
    day: date,
    articles: list[Article],
    newer: date | None = None,
    older: date | None = None,
) -> str:
    """Return the HTML page for one day. newer/older are the days to link to, if any."""
    template = env.get_template("day.html")
    return template.render(day=day, articles=articles, newer=newer, older=older, active="today")


def render_archive(days: list[Day]) -> str:
    """Return the archive page. days must be newest first."""
    # groupby joins neighbours with the same key, so days in one month become one group.
    months = [
        (month, list(month_days))
        for month, month_days in groupby(days, key=lambda d: d[0].strftime("%B %Y"))
    ]
    template = env.get_template("archive.html")
    return template.render(months=months, day_count=len(days), active="archive")


def _write(path: Path, html: str) -> None:
    path.write_text(html, encoding="utf-8")


def build_site(data_dir: Path = Path("data"), site_dir: Path = Path("site")) -> Path:
    """Build the whole site from every saved day, and return the path of index.html.

    site/YYYY-MM-DD.html  one page per day
    site/index.html       a copy of the newest day
    site/archive.html     a list of every day
    site/style.css        copied from static/
    """
    # File names are dates (YYYY-MM-DD), so sorting the names sorts by date.
    files = sorted(data_dir.glob("*.json"), reverse=True)  # newest first
    days = [load(path) for path in files]

    site_dir.mkdir(parents=True, exist_ok=True)
    for i, (day, articles) in enumerate(days):
        newer = days[i - 1][0] if i > 0 else None
        older = days[i + 1][0] if i + 1 < len(days) else None
        html = render_day(day, articles, newer=newer, older=older)
        _write(site_dir / f"{day.isoformat()}.html", html)
        if i == 0:
            _write(site_dir / "index.html", html)  # the front page is the newest day

    archive = render_archive(days)
    _write(site_dir / "archive.html", archive)
    if not days:
        _write(site_dir / "index.html", archive)  # nothing saved yet: show the empty archive

    shutil.copyfile(STATIC_DIR / "style.css", site_dir / "style.css")
    return site_dir / "index.html"
