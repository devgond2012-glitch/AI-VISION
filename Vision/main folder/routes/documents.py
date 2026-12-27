from flask import Blueprint, jsonify, request

from ai_engine.long_context import index_session_document
from automation.pdf_tool import handle_pdf_command
from core.compat import resolve_main_attr
from routes import SUPPORTED_MODEL_PROVIDERS
from services.document_service import (
    answer_document_question,
    extract_uploaded_document,
    generate_structured_document,
)

__all__ = [
    "bp",
    "extract_uploaded_document",
]

bp = Blueprint("documents", __name__)


@bp.route("/api/documents/extract", methods=["POST"])
def extract_document_api():
    upload = request.files.get("file")
    if upload is None:
        return jsonify({"error": "Choose a document to upload."}), 400
    try:
        filename, text = extract_uploaded_document(upload)
    except OverflowError as exc:
        return jsonify({"error": str(exc)}), 413
    except (
        ValueError,
        UnicodeError,
        OSError,
        EOFError,
    ) as exc:
        return jsonify({"error": str(exc)}), 422
    session_id = str(request.form.get("session_id", "default")).strip() or "default"
    chunks = index_session_document(session_id, filename, text)
    return jsonify({"filename": filename, "text": text, "chunks_indexed": len(chunks)})


@bp.route("/api/documents/summarize", methods=["POST"])
def summarize_uploaded_document_api():
    upload = request.files.get("file")
    if upload is None:
        return jsonify({"error": "Choose a document to summarize."}), 400
    try:
        filename, text = extract_uploaded_document(upload)
    except OverflowError as exc:
        return jsonify({"error": str(exc)}), 413
    except (
        ValueError,
        UnicodeError,
        OSError,
        EOFError,
    ) as exc:
        return jsonify({"error": str(exc)}), 422
    result = resolve_main_attr("handle_pdf_command", handle_pdf_command)(
        f"Summarize this and create a PDF: {text}"
    )
    if not result:
        return jsonify({"error": "The document could not be summarized."}), 422
    result["source_filename"] = filename
    return jsonify(result)


@bp.route("/api/documents/generate", methods=["POST"])
def generate_document_api():
    data = request.get_json(silent=True) or {}
    fmt = str(data.get("format", "pdf")).strip().lower()
    prompt = str(data.get("prompt", "")).strip()
    if fmt not in {"pdf", "docx"}:
        return jsonify({"error": "Format must be pdf or docx."}), 422
    if not prompt:
        return jsonify({"error": "Enter a topic or instructions for the document."}), 400
    if len(prompt) > 20_000:
        return jsonify({"error": "Document prompt must be 20,000 characters or fewer."}), 413

    provider = str(data.get("model", "groq")).strip().lower()
    if provider not in SUPPORTED_MODEL_PROVIDERS:
        provider = "groq"

    return jsonify(generate_structured_document(prompt=prompt, fmt=fmt, provider=provider))


@bp.route("/api/documents/ask", methods=["POST"])
def ask_uploaded_document_api():
    data = request.get_json(silent=True) or {}
    document = str(data.get("document", "")).strip()
    question = str(data.get("question", "")).strip()
    if not document or not question:
        return jsonify({"error": "Upload a document and enter a question."}), 400
    if len(document) > 50_000:
        return jsonify({
            "error": "Document text is too large for one question (maximum 50,000 characters)."
        }), 413
    if len(question) > 2_000:
        return jsonify({"error": "Questions must be 2,000 characters or fewer."}), 413
    session_id = str(data.get("session_id", "default")).strip() or "default"
    provider = data.get("model", "groq")
    if not isinstance(provider, str) or provider not in SUPPORTED_MODEL_PROVIDERS:
        return jsonify({"error": "Unsupported AI provider. Choose groq or gemini."}), 422
    source_name = str(data.get("filename", "uploaded_document")).strip() or "uploaded_document"
    reply, chunks_used = answer_document_question(
        document=document,
        question=question,
        session_id=session_id,
        provider=provider,
        filename=source_name,
    )
    return jsonify({"reply": reply, "chunks_used": chunks_used})
