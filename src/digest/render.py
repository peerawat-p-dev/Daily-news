"""Turn saved days into HTML pages, using the Jinja2 templates in templates/."""

from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from digest.models import Article

# This file is src/digest/render.py, so going up 3 levels reaches the project folder.
TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"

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


def render_day(day: date, articles: list[Article]) -> str:
    """Return the HTML page for one day."""
    template = env.get_template("day.html")
    return template.render(day=day, articles=articles)
