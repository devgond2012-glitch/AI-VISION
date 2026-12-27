"""Web search and internet/YouTube learning services."""

from ai_engine.web_search import (
    limit_text,
    requires_live_search,
    search_web,
    should_search_web,
)
from learning.learner import (
    LearningError,
    auto_learn_exchange,
    auto_learn_user_message,
    find_youtube_url,
    learn_from_web,
    learn_from_youtube,
)

__all__ = [
    "LearningError",
    "auto_learn_exchange",
    "auto_learn_user_message",
    "find_youtube_url",
    "learn_from_web",
    "learn_from_youtube",
    "limit_text",
    "requires_live_search",
    "search_web",
    "should_search_web",
]
