import hashlib
import html
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus
from xml.etree import ElementTree

import httpx

SOURCE_NAME_PATTERN = re.compile(r"<[^>]+>")


class NewsArticleResult:
    def __init__(
        self,
        *,
        external_id: str,
        title: str,
        url: str,
        source_name: str,
        published_at: datetime | None,
        description: str,
    ) -> None:
        self.external_id = external_id
        self.title = title
        self.url = url
        self.source_name = source_name
        self.published_at = published_at
        self.description = description


def _plain_text(value: str) -> str:
    text = SOURCE_NAME_PATTERN.sub(" ", html.unescape(value))
    return " ".join(text.split())


def search_news(query: str, *, limit: int = 20) -> list[NewsArticleResult]:
    url = (
        "https://news.google.com/rss/search?"
        f"q={quote_plus(query)}&hl=en-US&gl=US&ceid=US:en"
    )
    with httpx.Client(timeout=15.0, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()

    root = ElementTree.fromstring(response.content)
    articles: list[NewsArticleResult] = []
    seen: set[str] = set()

    for item in root.findall(".//item"):
        title = _plain_text(item.findtext("title", default=""))
        link = item.findtext("link", default="").strip()
        if not title or not link or link in seen:
            continue
        seen.add(link)

        source_element = item.find("source")
        source_name = (
            _plain_text(source_element.text or "")
            if source_element is not None
            else "Google News"
        )
        source_url = source_element.get("url", "") if source_element is not None else ""

        description = _plain_text(item.findtext("description", default=""))
        pub_date = item.findtext("pubDate")
        published_at: datetime | None = None
        if pub_date:
            try:
                parsed = parsedate_to_datetime(pub_date)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                published_at = parsed.astimezone(UTC)
            except TypeError, ValueError:
                published_at = None

        external_id = hashlib.sha256(link.encode()).hexdigest()[:32]
        articles.append(
            NewsArticleResult(
                external_id=external_id,
                title=title,
                url=link,
                source_name=source_name or source_url or "Google News",
                published_at=published_at,
                description=description,
            )
        )
        if len(articles) >= limit:
            break
    return articles
