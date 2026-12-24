import re

TIME_COMMAND_PATTERN = re.compile(
    r"(?:what(?:'s| is) (?:the )?(?:current )?time|what time is it|"
    r"tell me (?:the )?(?:current )?time|(?:current )?time(?: now)?|"
    r"time bata(?:o|iye)|time kya hua|abhi ka time(?: batao| bataiye)?|"
    r"(?:abhi )?kitna time hua|samay kya hua)",
    re.IGNORECASE,
)


def decide(user):
    """Classify a chat message into a high-level intent route."""
    user = (user or "").lower().strip()
    if user.startswith(("generate video", "create video", "video banao", "video bana do")) or "shorts" in user:
        return "VIDEO"
    image_commands = (
        "generate image", "create image", "generate a realistic image",
        "create a realistic image", "make an image", "make a realistic image",
        "image banao", "photo banao", "tasveer banao", "picture banao",
    )
    image_words = ("image", "photo", "picture", "tasveer", "chitra")
    image_verbs = ("generate", "create", "make", "draw", "banao", "bana do", "dikhao")
    if user.startswith(image_commands) or (
        any(word in user for word in image_words)
        and any(verb in user for verb in image_verbs)
    ):
        return "IMAGE"
    if any(word in user for word in (
        "bhk", "sqft", "square feet", "bath", "bathroom",
        "house price prediction", "ghar ki price", "house price",
    )):
        return "PRICE"
    if TIME_COMMAND_PATTERN.fullmatch(user.rstrip(" ?!.")):
        return "TIME"
    if user.startswith(("kuch seekho", "mujhe sikhao", "learn ", "study ")):
        return "LEARN"
    return "AI"


def remove_command_words(text, words):
    """Strip command keywords from user text before passing a prompt downstream."""
    for word in words:
        text = re.sub(re.escape(word), "", text, flags=re.IGNORECASE)
    return text.strip()
