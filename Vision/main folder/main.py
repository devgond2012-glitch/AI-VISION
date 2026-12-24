import threading

from ai_engine.chat_orchestrator import (
    chat_response,
    handle_vexa_command,
    image_engine_error,
    media_error,
    process_chat_message,
)
from ai_engine.intent_router import (
    TIME_COMMAND_PATTERN,
    decide,
    remove_command_words,
)
from ai_engine.llm_service import (
    ask_groq,
    client as groq_client,
    learn_from_internet,
    summarize_learning_source,
)
from ai_engine.web_search import search_web
from automation.attachment_tool import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    AttachmentError,
    MAX_UPLOAD_BYTES,
    process_attachment,
)
from automation.browser_tool import handle_open_command
from automation.live_control import handle_live_command, handle_utility_command
from automation.offline_voice import (
    ALLOWED_AUDIO_EXTENSIONS,
    MAX_AUDIO_BYTES,
    OfflineTranscriptionError,
    transcribe_audio,
)
from automation.pdf_tool import handle_pdf_command
from automation.voice_service import (
    MAX_SPEECH_CHARACTERS,
    VoiceSynthesisError,
    get_available_voices,
    get_selected_voice,
    synthesize_speech,
)
from automation.workspace_inspector import (
    WorkspaceUnavailableError,
    build_workspace_snapshot,
    resolve_workspace_root,
)
from core.app_factory import create_app
from core.config import (
    BASE_DIR,
    GEMINI_KEY,
    GROQ_KEY,
    MODEL_FILE,
    OUTPUT_DIR,
    RESOURCE_DIR,
    TAVILY_KEY,
)
from core.security import hosted_web_enabled, require_hosted_login
from learning.learner import (
    LearningError,
    auto_learn_user_message,
    find_youtube_url,
    learn_from_youtube,
)
from media.media_service import (
    ImageGenerationError,
    check_image_engine,
    generate_image,
    video_background,
    video_jobs,
    video_jobs_lock,
)
from ml.price_predictor import extract_house_details, model, predict_house_price
from routes import SUPPORTED_MODEL_PROVIDERS
from routes.documents import extract_uploaded_document

app = create_app()


if __name__ == "__main__":
    if not GROQ_KEY:
        print("Warning: GROQ_API_KEY missing hai.")
    if not (TAVILY_KEY or GEMINI_KEY):
        print("Warning: Configure TAVILY_API_KEY or GEMINI_API_KEY for web search.")
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
