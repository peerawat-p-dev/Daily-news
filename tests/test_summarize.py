"""Tests for digest.summarize. Run with: python -m pytest"""

import pytest

from digest.models import Article
from digest.summarize import SummaryError, add_summaries, build_messages, parse_summaries


def make(title: str) -> Article:
    return Article(title=title, url=f"https://example.com/{title}", source="hackernews")


# --- build_messages ---


def test_messages_have_instructions_then_stories():
    messages = build_messages([make("a"), make("b")])
    assert [m["role"] for m in messages] == ["system", "user"]


def test_stories_are_numbered_from_one():
    user = build_messages([make("first"), make("second")])[1]["content"]
    assert "1. [hackernews] first" in user
    assert "2. [hackernews] second" in user
    assert "https://example.com/second" in user


# --- parse_summaries ---


def test_reads_one_summary_per_story():
    assert parse_summaries('{"1": "One.", "2": "Two."}', 2) == ["One.", "Two."]


def test_order_comes_from_the_numbers_not_the_json():
    assert parse_summaries('{"2": "Two.", "1": "One."}', 2) == ["One.", "Two."]


def test_missing_or_empty_summary_becomes_none():
    assert parse_summaries('{"1": "One.", "3": "  "}', 3) == ["One.", None, None]


def test_non_text_summary_becomes_none():
    assert parse_summaries('{"1": 42}', 1) == [None]


def test_extra_numbers_are_ignored():
    assert parse_summaries('{"1": "One.", "9": "Nine."}', 1) == ["One."]


def test_code_block_around_json_is_removed():
    assert parse_summaries('```json\n{"1": "One."}\n```', 1) == ["One."]


def test_spaces_around_summary_are_removed():
    assert parse_summaries('{"1": "  One.  "}', 1) == ["One."]


@pytest.mark.parametrize("text", ["Sorry, I can't help.", '["One."]', ""])
def test_answer_that_is_not_a_json_object_raises(text):
    with pytest.raises(SummaryError):
        parse_summaries(text, 1)


# --- add_summaries ---


def test_fills_in_summaries_and_skips_none():
    a, b = make("a"), make("b")
    result = add_summaries([a, b], ["About a.", None])
    assert result[0].summary == "About a."
    assert result[1] is b  # unchanged article, not a copy


def test_original_articles_are_not_changed():
    a = make("a")
    add_summaries([a], ["About a."])
    assert a.summary is None
