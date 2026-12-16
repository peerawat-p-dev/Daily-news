"""Short AI summaries for each story, made with GitHub Models (free with GITHUB_TOKEN).

This file has two halves:
- build_messages(): turns stories into the question we send to the AI.
- parse_summaries(): turns the AI's answer back into one summary per story.
Neither one uses the internet, so both are easy to test.
"""

import json
from dataclasses import replace

from digest.models import Article

# The instructions the AI follows for every request.
SYSTEM_PROMPT = (
    "You write short summaries for a daily tech-news website. "
    "For each numbered story, write one or two plain sentences (at most 40 words) "
    "saying what it is about and why a developer might care. "
    "Do not start with 'This article' or repeat the title word for word. "
    "If you don't know enough about a story, write a careful summary from its title only. "
    'Answer with JSON only, like {"1": "summary", "2": "summary"}.'
)


class SummaryError(Exception):
    """Raised when we get no usable summaries at all from the AI."""


def build_messages(articles: list[Article]) -> list[dict]:
    """Build the chat messages that ask for one summary per article.

    The stories are numbered from 1, so the answer can say which summary is for which story.
    """
    lines = []
    for number, article in enumerate(articles, start=1):
        lines.append(f"{number}. [{article.source}] {article.title}")
        lines.append(f"   {article.url}")
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(lines)},
    ]


def parse_summaries(text: str, count: int) -> list[str | None]:
    """Read the AI's JSON answer and return `count` summaries, in story order.

    A story the AI skipped (or answered with something that isn't text) gets None.
    Raises SummaryError if the answer isn't a JSON object at all.
    """
    text = text.strip()
    # Models sometimes wrap JSON in a Markdown code block: ```json ... ```
    if text.startswith("```"):
        text = text.strip("`")
        text = text.removeprefix("json").strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SummaryError(f"the AI's answer is not JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SummaryError("the AI's answer is not a JSON object")

    summaries = []
    for number in range(1, count + 1):
        value = data.get(str(number))  # JSON keys are always text: "1", not 1
        if isinstance(value, str) and value.strip():
            summaries.append(value.strip())
        else:
            summaries.append(None)
    return summaries


def add_summaries(articles: list[Article], summaries: list[str | None]) -> list[Article]:
    """Return new Articles with their summaries filled in.

    Articles are frozen (can't be changed), so replace() makes a copy with one field changed.
    A None summary leaves that article as it was.
    """
    result = []
    for article, summary in zip(articles, summaries, strict=True):
        result.append(replace(article, summary=summary) if summary else article)
    return result
