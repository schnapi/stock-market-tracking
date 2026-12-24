from datetime import UTC, datetime

import httpx
import pytest

from app.core.config import settings
from app.modules.research.providers import rss, summarizer


def test_search_news_parses_articles_and_filters_invalid_entries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    xml = b"""\
    <rss><channel>
      <item>
        <title>&lt;b&gt;Apple&lt;/b&gt; shares rise</title>
        <link>https://news.example/1</link>
        <source url="https://source.example">Market &amp; More</source>
        <description>&lt;p&gt;AAPL gains&lt;/p&gt;</description>
        <pubDate>Wed, 24 Dec 2025 12:00:00 GMT</pubDate>
      </item>
      <item>
        <title>Duplicate link</title>
        <link>https://news.example/1</link>
      </item>
      <item>
        <title>  </title>
        <link>https://news.example/empty</link>
      </item>
      <item>
        <title>Energy markets</title>
        <link>https://news.example/2</link>
        <source url="https://source.example/energy"></source>
        <description>  Oil price update  </description>
        <pubDate>not a valid date</pubDate>
      </item>
      <item>
        <title>Technology markets</title>
        <link>https://news.example/3</link>
      </item>
    </channel></rss>
    """

    def get_response(_client: httpx.Client, url: str) -> httpx.Response:
        return httpx.Response(
            200,
            content=xml,
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.Client, "get", get_response)

    articles = rss.search_news("Apple / AAPL", limit=3)

    assert len(articles) == 3
    assert articles[0].title == "Apple shares rise"
    assert articles[0].description == "AAPL gains"
    assert articles[0].source_name == "Market & More"
    assert articles[0].published_at == datetime(2025, 12, 24, 12, tzinfo=UTC)
    assert len(articles[0].external_id) == 32
    assert articles[1].source_name == "https://source.example/energy"
    assert articles[1].published_at is None
    assert articles[2].source_name == "Google News"


def test_search_news_raises_for_failed_http_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def get_response(_client: httpx.Client, url: str) -> httpx.Response:
        return httpx.Response(
            503,
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.Client, "get", get_response)

    with pytest.raises(httpx.HTTPStatusError):
        rss.search_news("stocks")


def test_extractive_summary_uses_description_then_title_and_truncates() -> None:
    assert summarizer.extractive_summary(" Headline ", " Article text ") == (
        "Article text"
    )
    assert summarizer.extractive_summary(" Headline ", " ") == "Headline"
    summary = summarizer.extractive_summary("", "x" * 501)
    assert summary == f"{'x' * 497}..."
    assert len(summary) == 500


def test_summarize_article_uses_extractive_fallback_without_provider(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "NEWS_LLM_API_KEY", None)
    monkeypatch.setattr(settings, "NEWS_LLM_BASE_URL", None)

    assert (
        summarizer.summarize_article(
            title="Company update",
            description="A brief report",
            query="company",
        )
        == "A brief report"
    )


def test_summarize_article_uses_provider_and_limits_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "NEWS_LLM_API_KEY", "test-key")
    monkeypatch.setattr(settings, "NEWS_LLM_BASE_URL", "https://llm.example/v1/")
    call: dict[str, object] = {}

    def post(
        _client: httpx.Client,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, object],
    ) -> httpx.Response:
        call.update(url=url, headers=headers, payload=json)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": " " + "s" * 3001 + " "}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.Client, "post", post)

    summary = summarizer.summarize_article(
        title="Company update",
        description="A brief report",
        query="company",
    )

    assert len(summary) == 3000
    assert call["url"] == "https://llm.example/v1/chat/completions"
    assert call["headers"] == {
        "Authorization": "Bearer test-key",
        "Content-Type": "application/json",
    }
    payload = call["payload"]
    assert isinstance(payload, dict)
    messages = payload["messages"]
    assert isinstance(messages, list)
    user_message = messages[1]
    assert isinstance(user_message, dict)
    assert "Watchlist query: company" in user_message["content"]


@pytest.mark.parametrize(
    "response_json",
    [
        {"choices": []},
        {"choices": [{"message": {"content": " "}}]},
    ],
)
def test_summarize_article_falls_back_for_empty_or_invalid_provider_response(
    monkeypatch: pytest.MonkeyPatch,
    response_json: dict[str, object],
) -> None:
    monkeypatch.setattr(settings, "NEWS_LLM_API_KEY", "test-key")
    monkeypatch.setattr(settings, "NEWS_LLM_BASE_URL", "https://llm.example")

    def post(
        _client: httpx.Client,
        url: str,
        **_kwargs: object,
    ) -> httpx.Response:
        return httpx.Response(
            200,
            json=response_json,
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.Client, "post", post)

    assert (
        summarizer.summarize_article(
            title="Company update",
            description="A brief report",
            query="company",
        )
        == "A brief report"
    )
