from datetime import date
from urllib.parse import urlsplit

import requests

from core.config import (
    GEMINI_KEY,
    GEMINI_MODEL,
    MAX_SEARCH_CONTEXT_CHARS,
    TAVILY_KEY,
)


def limit_text(text, maximum, label):
    text = str(text or "")
    if len(text) <= maximum:
        return text
    marker = f"\n\n[{label}: middle content omitted]\n\n"
    preserved = max(0, maximum - len(marker))
    beginning = preserved * 3 // 4
    ending = preserved - beginning
    return text[:beginning] + marker + text[-ending:]


def should_search_web(text):
    search_words = (
        "search", "find", "latest", "current", "today", "news", "weather",
        "bitcoin", "crypto", "stock", "share price", "who is", "what is",
        "when is", "where is", "aaj", "current price", "search karo",
    )
    normalized = (text or "").lower()
    return any(word in normalized for word in search_words)


def requires_live_search(text):
    current_words = (
        "latest", "current", "today", "news", "weather", "aaj",
        "abhi", "is waqt", "current price", "latest price", "today's",
    )
    normalized = (text or "").lower()
    return any(word in normalized for word in current_words)


def _is_safe_source_url(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = urlsplit(value.strip())
        return (
            parsed.scheme.casefold() in {"http", "https"}
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
        )
    except ValueError:
        return False


def _search_with_gemini(query):
    if not GEMINI_KEY:
        return "", []
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=GEMINI_KEY)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=query,
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
            ),
        )
        text = (getattr(response, "text", None) or "").strip()
        sources = []
        candidates = getattr(response, "candidates", None) or []
        if candidates:
            meta = getattr(candidates[0], "grounding_metadata", None)
            chunks = getattr(meta, "grounding_chunks", None) or []
            for ch in chunks:
                web = getattr(ch, "web", None)
                url = getattr(web, "uri", None) if web else None
                title = getattr(web, "title", None) if web else "Web Source"
                if url and _is_safe_source_url(url) and not any(s["url"] == url for s in sources):
                    sources.append({"title": limit_text(title or url, 240, "Title truncated"), "url": url, "content": ""})
        if not text:
            return "", []
        return limit_text(f"Gemini web search summary:\n{text}", MAX_SEARCH_CONTEXT_CHARS, "Search context limit reached"), sources
    except Exception as exc:
        print("Gemini Web Search Error:", type(exc).__name__)
        return "", []


def search_web(query):
    query = str(query or "").strip()[:1000]
    if not query:
        return "", []
    if not TAVILY_KEY:
        return _search_with_gemini(query)
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            headers={
                "Authorization": f"Bearer {TAVILY_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "query": f"{query} {date.today().isoformat()}",
                "search_depth": "advanced" if requires_live_search(query) else "basic",
                "max_results": 4 if requires_live_search(query) else 3,
                "include_answer": False,
                "include_raw_content": False,
                "topic": "news" if any(term in query.lower() for term in ("news", "headlines", "khabar")) else "general",
                "time_range": "week" if any(term in query.lower() for term in ("news", "headlines", "khabar")) else None,
            },
            timeout=20,
        )
        response.raise_for_status()
        results = response.json().get("results", [])
        context = []
        sources = []
        for item in results:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not _is_safe_source_url(url):
                continue
            title = limit_text(item.get("title", "Source"), 240, "Title truncated")
            content = limit_text(item.get("content", ""), 1200, "Excerpt truncated")
            context.append(f"Title: {title}\nContent: {content}\nURL: {url}")
            sources.append({
                "title": title,
                "url": url,
                "content": content,
            })
        if sources:
            return limit_text("\n\n".join(context), MAX_SEARCH_CONTEXT_CHARS, "Search context limit reached"), sources
    except Exception as exc:
        print("Tavily Search Error:", type(exc).__name__)
    return _search_with_gemini(query)
