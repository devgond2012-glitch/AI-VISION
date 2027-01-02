import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# BASE_DIR is the root of the Vision project
CORE_DIR = os.path.abspath(os.path.dirname(__file__))
MAIN_DIR = os.path.abspath(os.path.join(CORE_DIR, os.pardir))
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", os.path.join(MAIN_DIR, os.pardir))).resolve()
IS_FROZEN = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    APP_DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Vision"
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    BASE_DIR = str(APP_DATA_DIR)
elif os.getenv("VISION_DATA_DIR"):
    APP_DATA_DIR = Path(os.environ["VISION_DATA_DIR"]).expanduser().resolve()
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    BASE_DIR = str(APP_DATA_DIR)
else:
    BASE_DIR = os.path.abspath(os.path.join(MAIN_DIR, os.pardir))
    APP_DATA_DIR = Path(BASE_DIR)

# Locate and load environment files from highest to lowest priority without overwriting
ENV_CANDIDATES = [
    str(APP_DATA_DIR / ".env.local"),
    os.path.join(MAIN_DIR, ".env.local"),
    os.path.join(BASE_DIR, ".env.local"),
    os.path.join(MAIN_DIR, ".env"),
    os.path.join(BASE_DIR, ".env"),
]
ENV_FILE = next((path for path in ENV_CANDIDATES if os.path.isfile(path)), None)
_seen_env_paths = set()
for _env_path in ENV_CANDIDATES:
    _resolved_env = os.path.abspath(_env_path)
    if _resolved_env not in _seen_env_paths and os.path.isfile(_resolved_env):
        _seen_env_paths.add(_resolved_env)
        load_dotenv(dotenv_path=_resolved_env, override=False)

OUTPUT_DIR = os.path.join(BASE_DIR, "generated")
MEMORY_FILE = os.path.join(BASE_DIR, "memory.json")
MODEL_FILE = os.path.join(BASE_DIR, "model.pkl")
WHISPER_MODEL_PATH = Path(
    os.getenv(
        "VISION_WHISPER_MODEL",
        RESOURCE_DIR / "models" / "whisper" / "base.pt"
        if IS_FROZEN
        else Path.home() / ".cache" / "whisper" / "base.pt",
    )
).resolve()
MAX_HISTORY_MESSAGES = 6
MAX_PROMPT_CHARS = int(os.getenv("MAX_PROMPT_CHARS", "60000"))
MAX_SEARCH_CONTEXT_CHARS = int(os.getenv("MAX_SEARCH_CONTEXT_CHARS", "16000"))
MAX_LEARNED_NOTE_CHARS = int(os.getenv("MAX_LEARNED_NOTE_CHARS", "4000"))

GROQ_KEY = os.getenv("GROQ_API_KEY")
GEMINI_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
_hf_token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
HF_TOKEN = (
    _hf_token
    if _hf_token and not _hf_token.lower().startswith(("your_", "replace", "<"))
    else None
)
HF_IMAGE_MODEL = os.getenv("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell")
TAVILY_KEY = os.getenv("TAVILY_API_KEY")
_sarvam_key = os.getenv("SARVAM_API_KEY")
SARVAM_KEY = (
    _sarvam_key.strip()
    if _sarvam_key and not _sarvam_key.strip().lower().startswith(("your_", "replace", "<"))
    else None
)
SARVAM_BASE_URL = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")
SARVAM_TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
SARVAM_TTS_SPEAKER = os.getenv("SARVAM_TTS_SPEAKER", "shubh")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
AI_MAX_COMPLETION_TOKENS = int(os.getenv("AI_MAX_COMPLETION_TOKENS", "4096"))

os.makedirs(OUTPUT_DIR, exist_ok=True)
