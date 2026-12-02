import os

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
OUTPUT_DIR = os.path.join(BASE_DIR, "generated")
MEMORY_FILE = os.path.join(BASE_DIR, "memory.json")
MODEL_FILE = os.path.join(BASE_DIR, "model.pkl")
MAX_HISTORY_MESSAGES = 12
MAX_PROMPT_CHARS = int(os.getenv("MAX_PROMPT_CHARS", "60000"))
MAX_SEARCH_CONTEXT_CHARS = int(os.getenv("MAX_SEARCH_CONTEXT_CHARS", "16000"))
MAX_LEARNED_NOTE_CHARS = int(os.getenv("MAX_LEARNED_NOTE_CHARS", "4000"))

GROQ_KEY = os.getenv("GROQ_API_KEY")
OPENAI_KEY = os.getenv("OPENAI_API_KEY")
TAVILY_KEY = os.getenv("TAVILY_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
AI_MAX_COMPLETION_TOKENS = int(os.getenv("AI_MAX_COMPLETION_TOKENS", "4096"))
IMAGE_API_URL = os.getenv(
    "IMAGE_API_URL",
    "http://127.0.0.1:7860/sdapi/v1/txt2img",
)

os.makedirs(OUTPUT_DIR, exist_ok=True)
