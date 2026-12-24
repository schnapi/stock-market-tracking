import httpx

from app.core.config import settings


def extractive_summary(title: str, description: str) -> str:
    source = description.strip() or title.strip()
    if len(source) <= 500:
        return source
    return f"{source[:497].rstrip()}..."


def summarize_article(*, title: str, description: str, query: str) -> str:
    fallback = extractive_summary(title, description)
    if not settings.NEWS_LLM_API_KEY or not settings.NEWS_LLM_BASE_URL:
        return fallback

    prompt = (
        "Summarize this news item for a portfolio watchlist. "
        "Use neutral language, three sentences maximum, and do not add facts "
        "not supported by the article text.\n\n"
        f"Watchlist query: {query}\n"
        f"Headline: {title}\n"
        f"Article context: {description or title}"
    )
    headers = {
        "Authorization": f"Bearer {settings.NEWS_LLM_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.NEWS_LLM_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You summarize news neutrally and cite uncertainty.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 180,
    }

    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{str(settings.NEWS_LLM_BASE_URL).rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        summary = str(content).strip()
        return summary[:3000] if summary else fallback
    except httpx.HTTPError, KeyError, IndexError, TypeError, ValueError:
        return fallback
