import re
import webbrowser
from urllib.parse import quote_plus, urlsplit

SITES = {
    "youtube": ("https://www.youtube.com", "https://www.youtube.com/results?search_query={query}"),
    "google": ("https://www.google.com", "https://www.google.com/search?q={query}"),
    "bing": ("https://www.bing.com", "https://www.bing.com/search?q={query}"),
    "duckduckgo": ("https://duckduckgo.com", "https://duckduckgo.com/?q={query}"),
    "github": ("https://github.com", "https://github.com/search?q={query}"),
    "instagram": ("https://www.instagram.com", "https://www.instagram.com/explore/search/keyword/?q={query}"),
    "facebook": ("https://www.facebook.com", "https://www.facebook.com/search/top/?q={query}"),
    "wikipedia": ("https://www.wikipedia.org", "https://en.wikipedia.org/w/index.php?search={query}"),
    "whatsapp": ("https://web.whatsapp.com", None),
    "amazon": ("https://www.amazon.com", "https://www.amazon.com/s?k={query}"),
    "netflix": ("https://www.netflix.com", None),
    "reddit": ("https://www.reddit.com", "https://www.reddit.com/search/?q={query}"),
    "linkedin": ("https://www.linkedin.com", "https://www.linkedin.com/search/results/all/?keywords={query}"),
    "twitter": ("https://x.com", "https://x.com/search?q={query}"),
    "x": ("https://x.com", "https://x.com/search?q={query}"),
    "gmail": ("https://mail.google.com", None),
    "maps": ("https://www.google.com/maps", "https://www.google.com/maps/search/?api=1&query={query}"),
    "spotify": ("https://open.spotify.com", "https://open.spotify.com/search/{query}"),
    "stackoverflow": ("https://stackoverflow.com", "https://stackoverflow.com/search?q={query}"),
}

OPEN_PATTERN = re.compile(r"^\s*open\s+(.+?)\s*$", re.IGNORECASE)
SEARCH_PATTERN = re.compile(
    r"\s+(?:and\s+)?search(?:\s+(?:for|this)(?:\s+for)?)?\s+(.+?)\s*$",
    re.IGNORECASE,
)


def parse_open_command(text):
    """Return a safe destination URL for an open command, or None."""
    match = OPEN_PATTERN.match(text or "")
    if not match:
        return None

    target = match.group(1).strip()
    query = None
    search_match = SEARCH_PATTERN.search(target)
    if search_match:
        query = search_match.group(1).strip()
        target = target[:search_match.start()].strip()

    target = re.sub(r"\s+website$", "", target, flags=re.IGNORECASE).strip()
    key = target.casefold().strip().rstrip(".,!?/")

    if key in SITES:
        base_url, search_url = SITES[key]
        if query and search_url:
            return search_url.format(query=quote_plus(query))
        if query:
            return f"https://www.google.com/search?q={quote_plus(target + ' ' + query)}"
        return base_url

    # Accept an explicit hostname, but never pass arbitrary schemes to the browser.
    host = key.removeprefix("https://").removeprefix("http://").split("/", 1)[0]
    parsed = urlsplit(f"https://{host}")
    if "." in host and parsed.hostname and " " not in host:
        base_url = f"https://{host}"
        if query:
            return f"https://www.google.com/search?q={quote_plus('site:' + host + ' ' + query)}"
        return base_url

    search_text = f"{target} {query}" if query else target
    return f"https://www.google.com/search?q={quote_plus(search_text)}"


def handle_open_command(text):
    """Open a requested website and return response details, or None."""
    url = parse_open_command(text)
    if url is None:
        return None

    opened = webbrowser.open(url, new=2, autoraise=True)
    if opened:
        reply = f"Opening {urlsplit(url).hostname}."
    else:
        reply = "Browser ko automatically open nahi kar paya. Neeche diya link use karo."
    return {"reply": reply, "url": url, "opened": opened}

