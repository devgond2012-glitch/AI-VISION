import json
import os
import tempfile
import threading
from datetime import datetime, timezone

from .config import BASE_DIR

CHAT_HISTORY_FILE = os.path.join(BASE_DIR, "chat_history.json")
history_lock = threading.Lock()


def _load():
    if not os.path.exists(CHAT_HISTORY_FILE):
        return {}
    try:
        with open(CHAT_HISTORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        print("Chat history load error:", exc)
        return {}


def _save(history):
    temporary_path = None
    try:
        handle, temporary_path = tempfile.mkstemp(
            prefix="chat_history_", suffix=".json", dir=BASE_DIR, text=True
        )
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump(history, file, ensure_ascii=False, indent=2)
        os.replace(temporary_path, CHAT_HISTORY_FILE)
    except Exception as exc:
        print("Chat history save error:", exc)
        if temporary_path and os.path.exists(temporary_path):
            os.remove(temporary_path)


def save_message(session_id, message, reply):
    session_id = str(session_id or "default").strip() or "default"
    message = str(message or "").strip()
    reply = str(reply or "").strip()
    if not message or not reply:
        return

    with history_lock:
        history = _load()
        chat = history.setdefault(session_id, {
            "id": session_id,
            "title": message[:60],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "messages": [],
        })
        if not chat.get("title"):
            chat["title"] = message[:60]
        chat.setdefault("messages", []).extend([
            {"role": "user", "content": message},
            {"role": "assistant", "content": reply},
        ])
        chat["messages"] = chat["messages"][-100:]
        chat["updated_at"] = datetime.now(timezone.utc).isoformat()
        history[session_id] = chat
        _save(history)


def list_chats():
    with history_lock:
        chats = []
        for chat in _load().values():
            chats.append({
                "id": chat.get("id"),
                "title": chat.get("title", "New chat"),
                "created_at": chat.get("created_at"),
                "updated_at": chat.get("updated_at"),
                "message_count": len(chat.get("messages", [])),
            })
        return sorted(chats, key=lambda item: item.get("updated_at") or "", reverse=True)


def get_chat(session_id):
    with history_lock:
        return _load().get(str(session_id or "").strip())


def delete_chat(session_id):
    with history_lock:
        history = _load()
        removed = history.pop(str(session_id or "").strip(), None) is not None
        if removed:
            _save(history)
        return removed

