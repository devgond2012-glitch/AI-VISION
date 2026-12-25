import base64
import inspect
import subprocess
import sys
import threading
import uuid
from datetime import datetime

from flask import jsonify

from ai_engine.brain import BrainAnalyzer, ResponseEvaluator, clear_session_state
from ai_engine.intelligence_core import IntelligenceRouter
from ai_engine.intent_router import decide, remove_command_words
from ai_engine.llm_service import (
    ask_groq,
    learn_from_internet,
    summarize_learning_source,
)
from automation.browser_tool import handle_open_command
from automation.file_generator import handle_file_generation_command
from automation.live_control import handle_utility_command
from automation.pdf_tool import handle_pdf_command
from automation.workspace_inspector import (
    WorkspaceUnavailableError,
    build_workspace_snapshot,
    resolve_workspace_root,
)
from core.compat import resolve_main_attr
from core.config import GEMINI_KEY, GROQ_KEY, RESOURCE_DIR
from core.memory_store import (
    clear_user_memory,
    get_learned_knowledge,
    get_manual_memories,
    get_user_profile,
    memory_command,
)
from core.security import hosted_web_enabled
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


def image_engine_error():
    """Return a setup error message when image generation is unavailable."""
    status = resolve_main_attr("check_image_engine", check_image_engine)()
    if status.get("configured", status.get("available", False)):
        return None
    return status.get("error") or "Image generation is not configured."


def media_error(message, status_code=503):
    """Build a structured media failure payload carrying its HTTP status code."""
    return {
        "error": message,
        "reply": message,
        "_http_status": status_code,
    }


def maybe_generate_educational_image(brain_plan):
    """Generate an educational illustration when BrainPlan requests one and an engine is configured."""
    if not brain_plan or not getattr(brain_plan, "needs_image", False) or not getattr(brain_plan, "image_prompt", None):
        return None, None
    try:
        status = resolve_main_attr("check_image_engine", check_image_engine)()
        if not status.get("configured", status.get("available", False)):
            return None, None
        raw_bytes = resolve_main_attr("generate_image", generate_image)(brain_plan.image_prompt)
        if raw_bytes:
            data_url = "data:image/png;base64," + base64.b64encode(raw_bytes).decode()
            caption = f"Visual illustration: {brain_plan.topic}" if brain_plan.topic else "Visual illustration"
            return data_url, caption
    except Exception as exc:
        print("Educational image generation skipped:", type(exc).__name__)
    return None, None


def chat_response(result):
    """Serialize an orchestrator response dictionary into a Flask JSON response."""
    result = dict(result)
    status_code = result.pop("_http_status", 200)
    return jsonify(result), status_code


def handle_vexa_command(user_message):
    """Launch the Vexa 3D Gesture Lab subprocess when explicitly requested."""
    message = user_message.lower().strip()

    vexa_commands = [
        "vexa 3d lab kholo",
        "vexa 3d lab open karo",
        "vexa launch karo",
        "vexa kholo",
        "vexa open karo",
        "3d lab kholo",
        "open 3d lab",
        "gesture lab kholo",
        "gesture kholo",
    ]

    if not any(command in message for command in vexa_commands):
        return None

    vexa_path = (
        resolve_main_attr("RESOURCE_DIR", RESOURCE_DIR)
        / "Gesture tech"
        / "Vexa.py"
    )

    if not vexa_path.exists():
        return f"Vexa file nahi mili: {vexa_path}"

    try:
        subprocess.Popen(
            [sys.executable, str(vexa_path)],
            cwd=str(vexa_path.parent),
        )
        return {"reply": "Vexa 3D Lab launch kar diya!"}
    except Exception as exc:
        return {"reply": f"Vexa launch nahi ho paya: {exc}"}


def process_chat_message(
    user,
    session_id,
    voice_mode=False,
    concise_response=False,
    auto_search=True,
    memory_enabled=True,
    model_provider="groq",
    image_attachments=None,
    attachment_mode=False,
    agent_id=None,
    task_mode=None,
    deep_thinking=False,
    tone=None,
    response_mode=None,
):
    """Route an incoming chat or live prompt across Vision's tools and AI services."""
    ask_groq_fn = resolve_main_attr("ask_groq", ask_groq)
    pdf_command_fn = resolve_main_attr("handle_pdf_command", handle_pdf_command)

    if not user:
        return {"reply": "Please message likhein."}
    if attachment_mode:
        pdf_result = pdf_command_fn(user)
        if pdf_result:
            return pdf_result
        request_options = {
            "auto_search": auto_search,
            "memory_enabled": memory_enabled,
            "model_provider": model_provider,
        }
        if image_attachments:
            request_options["image_attachments"] = image_attachments
        return {"reply": ask_groq_fn(user, session_id, **request_options)}

    if user.strip().casefold() == "/vision/struc":
        if hosted_web_enabled():
            return {
                "reply": (
                    "The hosted browser version cannot inspect files on your "
                    "computer. Use the Windows desktop app for local workspace inspection."
                )
            }
        try:
            workspace_root = resolve_main_attr(
                "resolve_workspace_root", resolve_workspace_root
            )()
            if workspace_root is None:
                return {
                    "reply": (
                        "Vision ka VS Code workspace locate nahi hua. Source app "
                        "ko project ke andar se chalayein ya VISION_WORKSPACE_DIRECTORY "
                        "set karein."
                    )
                }
            snapshot = resolve_main_attr(
                "build_workspace_snapshot", build_workspace_snapshot
            )(workspace_root)
        except (OSError, WorkspaceUnavailableError) as exc:
            return {"reply": f"Project structure nahi padh paya: {exc}"}
        return {"reply": snapshot["reply"], "workspace": snapshot}

    if memory_enabled:
        resolve_main_attr("auto_learn_user_message", auto_learn_user_message)(
            user, session_id
        )
    if not hosted_web_enabled():
        utility_result = resolve_main_attr(
            "handle_utility_command", handle_utility_command
        )(user)
        if utility_result is not None:
            return utility_result

    youtube_url = find_youtube_url(user)
    if youtube_url:
        try:
            summarizer = resolve_main_attr(
                "summarize_learning_source", summarize_learning_source
            )
            summary = resolve_main_attr("learn_from_youtube", learn_from_youtube)(
                youtube_url,
                summarizer,
                user_message=user,
            )
        except LearningError as exc:
            return {"reply": f"YouTube learning failed: {exc}"}
        return {
            "reply": "Maine video ke captions se ye seekha aur aapke learning notes mein save kiya:\n\n"
            + summary
        }

    vexa_result = None if hosted_web_enabled() else handle_vexa_command(user)
    if vexa_result:
        print("VEXA COMMAND DETECTED:", user)
        print("VEXA RESPONSE:", vexa_result)
        return vexa_result

    open_result = (
        None
        if hosted_web_enabled()
        else resolve_main_attr("handle_open_command", handle_open_command)(user)
    )
    if open_result:
        return open_result

    pdf_result = pdf_command_fn(user)
    if pdf_result:
        return pdf_result

    file_gen_result = handle_file_generation_command(user)
    if file_gen_result:
        return file_gen_result

    command = memory_command(user)
    if command == "SHOW":
        profile = get_user_profile(session_id)
        notes = get_learned_knowledge(session_id, limit=10)
        manual_memories = get_manual_memories(session_id)
        if not profile and not notes and not manual_memories:
            return {"reply": "Mujhe abhi koi saved detail ya learning note nahi mila."}
        sections = []
        if profile:
            details = ", ".join(f"{key}: {value}" for key, value in profile.items())
            sections.append(f"Aapke baare mein saved details: {details}.")
        if notes:
            learned = "\n".join(
                f"- {entry.get('question', 'Learning note')}: {entry.get('answer', '')}"
                for entry in notes
            )
            sections.append(f"Saved learning notes:\n{learned}")
        if manual_memories:
            saved = "\n".join(
                f"- {entry.get('title', 'Saved memory')}: {entry.get('content', '')}"
                for entry in manual_memories
            )
            sections.append(f"Manually saved memories:\n{saved}")
        return {"reply": "\n\n".join(sections)}
    if command == "CLEAR":
        clear_user_memory(session_id)
        clear_session_state(session_id)
        return {"reply": "Theek hai, maine aapki saved details aur learning notes clear kar diye."}

    action = decide(user)
    if action == "PRICE":
        active_model = resolve_main_attr("model", model)
        if active_model is None:
            return {"reply": "Price model not loaded."}
        details = extract_house_details(user)
        if not details:
            return {"reply": "Example: 3BHK 1500 sqft 2 bathrooms"}
        try:
            return {"reply": f"Predicted Price: {round(predict_house_price(details, active_model=active_model), 2)} lakh"}
        except Exception:
            return {"reply": "House details samajh nahi aaye."}
    if action == "TIME":
        return {"reply": datetime.now().strftime("%I:%M %p")}
    if action == "LEARN":
        topic = remove_command_words(user, ["kuch seekho", "mujhe sikhao", "learn", "study"]).strip()
        if not topic:
            return {"reply": "Sir, kis topic ke baare mein internet se seekhun?"}
        return {"reply": resolve_main_attr("learn_from_internet", learn_from_internet)(topic)}
    if action == "IMAGE":
        prompt = remove_command_words(user, [
            "generate realistic image", "generate a realistic image", "create a realistic image",
            "make an image", "generate image", "create image", "image banao", "photo banao",
            "tasveer banao", "picture banao", "bana do", "dikhao",
        ]).strip()
        if not prompt:
            return {"reply": "Sir, kis cheez ki image banani hai? Kripya description dein (Example: 'A futuristic sports car on a highway ki photo banao')."}
        engine_error = image_engine_error()
        if engine_error:
            return media_error(engine_error)
        image_error_cls = resolve_main_attr("ImageGenerationError", ImageGenerationError)
        try:
            image = resolve_main_attr("generate_image", generate_image)(prompt)
        except image_error_cls as exc:
            error = f"Image generation failed: {exc}"
            return media_error(error, exc.status_code)
        if image:
            return {"image": "data:image/png;base64," + base64.b64encode(image).decode()}
        error = "Image engine returned no image."
        return media_error(error, 502)
    if action == "VIDEO":
        topic = remove_command_words(
            user, ["generate video", "create video", "video banao", "video bana do", "shorts"]
        ) or "success and motivation"
        engine_error = image_engine_error()
        if engine_error:
            return media_error(engine_error)
        gemini_key = resolve_main_attr("GEMINI_KEY", GEMINI_KEY)
        groq_key = resolve_main_attr("GROQ_KEY", GROQ_KEY)
        if model_provider == "gemini" and not gemini_key:
            error = "Gemini is not configured to write the video script. Add GEMINI_API_KEY on the server."
            return media_error(error)
        if model_provider == "groq" and not groq_key:
            error = "Groq is not configured to write the video script. Add GROQ_API_KEY on the server."
            return media_error(error)
        job_id = uuid.uuid4().hex
        with video_jobs_lock:
            video_jobs[job_id] = {"status": "queued", "topic": topic, "video_url": None, "error": None}
        threading_mod = resolve_main_attr("threading", threading)
        video_worker = resolve_main_attr("video_background", video_background)
        threading_mod.Thread(
            target=video_worker,
            args=(topic, job_id, model_provider),
            daemon=True,
        ).start()
        return {
            "reply": "Video background mein generate ho raha hai.",
            "job_id": job_id,
            "status_url": f"/video_status/{job_id}",
        }

    request_options = {
        "voice_mode": voice_mode,
        "concise_response": concise_response,
        "auto_search": auto_search,
        "memory_enabled": memory_enabled,
        "model_provider": model_provider,
    }
    if image_attachments:
        request_options["image_attachments"] = image_attachments
    if agent_id and agent_id != "auto":
        request_options["agent_id"] = agent_id
    if task_mode and str(task_mode).upper() != "STANDARD":
        request_options["task_mode"] = task_mode
    if deep_thinking:
        request_options["deep_thinking"] = True
    if tone:
        request_options["tone"] = tone
    routing = IntelligenceRouter.route(
        prompt=user,
        preferred_agent_id=agent_id or "auto",
        selected_task_mode=task_mode or "STANDARD",
        has_attachments=bool(attachment_mode),
        has_visual_media=bool(image_attachments),
        deep_thinking=bool(deep_thinking),
    )
    brain_plan = BrainAnalyzer.analyze(
        prompt=user,
        session_id=session_id,
        requested_mode=response_mode,
        legacy_task_mode=task_mode,
        deep_thinking=bool(deep_thinking),
        concise_response=bool(concise_response),
    )
    try:
        sig = inspect.signature(ask_groq_fn)
        if "response_mode" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            if response_mode:
                request_options["response_mode"] = response_mode
        if "brain_plan" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            request_options["brain_plan"] = brain_plan
    except (TypeError, ValueError):
        pass

    reply_text = ask_groq_fn(user, session_id, **request_options)
    image_data_url, image_caption = maybe_generate_educational_image(brain_plan)
    payload = {
        "reply": reply_text,
        "routing": {
            "agent_id": routing.agent.id,
            "agent_name": routing.agent.name,
            "task_mode": routing.effective_task_mode,
            "deep_thinking": routing.use_deep_thinking,
            "rationale": routing.rationale,
        },
        "brain": ResponseEvaluator.evaluate(reply_text, brain_plan),
    }
    if image_data_url:
        payload["image"] = image_data_url
        payload["image_caption"] = image_caption
    return payload
