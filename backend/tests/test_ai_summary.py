from __future__ import annotations

from types import SimpleNamespace

import anthropic
import httpx
import pytest

from app.core.config import get_settings
from app.pipeline import BookAnalysis, ChapterAnalysis
from app.services import ai_summary

ANALYSIS = BookAnalysis(
    title="T",
    author="A",
    page_count=10,
    summary_sentences=["Soil matters.", "Water deeply."],
    key_points=["Soil matters."],
    keywords=["soil"],
    chapters=[
        ChapterAnalysis(
            "Ch 1", 1, 10, ["Soil matters."], ["soil"], context_sentences=["Soil matters.", "Compost feeds microbes."]
        )
    ],
    chunks=[],
)


class FakeMessages:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.kwargs = result, error, None

    def parse(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _install(monkeypatch, messages: FakeMessages):
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    monkeypatch.setattr(ai_summary.anthropic, "Anthropic", lambda **_: client)


def test_polish_disabled_without_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    get_settings.cache_clear()
    assert ai_summary.polish(ANALYSIS, "T", "A") is None
    get_settings.cache_clear()


def test_polish_maps_parsed_output(monkeypatch, with_key):
    parsed = ai_summary.BookAbstract(
        one_liner=" Good soil grows good food. ",
        summary="An overview.",
        key_ideas=[
            ai_summary.KeyIdeaOut(title="Feed the soil.", text="Compost keeps microbes alive."),
            ai_summary.KeyIdeaOut(title=" ", text="dropped: no title"),
        ],
        chapters=[
            ai_summary.ChapterOut(index=0, summary="Chapter text.", key_points=[" Feed microbes. ", "", "Mulch."]),
            ai_summary.ChapterOut(index=7, summary="x", key_points=[]),
        ],
    )
    messages = FakeMessages(SimpleNamespace(stop_reason="end_turn", parsed_output=parsed))
    _install(monkeypatch, messages)

    result = ai_summary.polish(ANALYSIS, "T", "A")
    assert result is not None
    assert result.one_liner == "Good soil grows good food."
    assert result.summary == "An overview."
    assert result.key_ideas == [ai_summary.KeyIdea("Feed the soil", "Compost keeps microbes alive.")]
    # out-of-range index dropped, empty points dropped
    assert result.chapters == {0: ai_summary.ChapterPolish("Chapter text.", ["Feed microbes.", "Mulch."])}
    assert messages.kwargs["fallbacks"] == "default"
    prompt = messages.kwargs["messages"][0]["content"]
    assert "[0] Ch 1" in prompt
    assert "Compost feeds microbes." in prompt  # the wider chapter context is sent
    assert "Keywords" not in prompt


def test_polish_returns_none_on_api_error(monkeypatch, with_key):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.InternalServerError("boom", response=httpx.Response(500, request=request), body=None)
    _install(monkeypatch, FakeMessages(error=error))
    assert ai_summary.polish(ANALYSIS, "T", "A") is None
