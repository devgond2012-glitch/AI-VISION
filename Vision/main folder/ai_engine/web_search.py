from datetime import date
import requests

from core.config import TAVILY_KEY, MAX_SEARCH_CONTEXT_CHARS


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


def search_web(query):
    if not TAVILY_KEY:
        return "", []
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
            title = item.get("title", "Source")
            url = item.get("url", "")
            context.append(f"Title: {title}\nContent: {item.get('content', '')}\nURL: {url}")
            sources.append({
                "title": title,
                "url": url,
                "content": item.get("content", ""),
            })
        return limit_text("\n\n".join(context), MAX_SEARCH_CONTEXT_CHARS, "Search context limit reached"), sources
    except Exception as exc:
        print("Tavily Search Error:", exc)
        return "", []
