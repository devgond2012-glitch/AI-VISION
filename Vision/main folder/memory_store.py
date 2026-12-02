import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone

from config import BASE_DIR, MEMORY_FILE

memory_lock = threading.Lock()
conversation_lock = threading.Lock()
conversation_history = {}


def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return {}
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        print("Memory load error:", exc)
        return {}


def save_memory(memory):
    temp_path = None
    try:
        fd, temp_path = tempfile.mkstemp(
            prefix="memory_", suffix=".json", dir=BASE_DIR, text=True
        )
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(memory, file, ensure_ascii=False, indent=4)
        os.replace(temp_path, MEMORY_FILE)
    except Exception as exc:
        print("Memory save error:", exc)
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


memory = load_memory()


def save_learned_exchange(session_id, question, answer):
    if not question or not answer:
        return
    with memory_lock:
        learned = memory.setdefault("_learned", {})
        entries = learned.setdefault(session_id, [])
        entries.append({
            "question": str(question).strip(),
            "answer": str(answer).strip(),
            "saved_at": datetime.now(timezone.utc).isoformat(),
        })
        learned[session_id] = entries[-100:]
        save_memory(memory)


def get_learned_knowledge(session_id, limit=8):
    with memory_lock:
        learned = memory.get("_learned", {})
        entries = learned.get(session_id, [])
        return list(entries[-limit:]) if isinstance(entries, list) else []


def learned_prompt(session_id):
    entries = get_learned_knowledge(session_id)
    if not entries:
        return ""
    notes = "\n".join(
        f"- Question: {entry.get('question', '')}\n  Learned answer: {entry.get('answer', '')}"
        for entry in entries
    )
    return "Saved learning notes from earlier conversations. Use only when relevant:\n" + notes


def get_user_profile(session_id):
    with memory_lock:
        profiles = memory.get("_profiles", {})
        profile = profiles.get(session_id, {})
        return dict(profile) if isinstance(profile, dict) else {}


def learn_user_profile(text, session_id):
    patterns = {
        "name": r"(?:my name is|mera naam|i am|i'm)\s+([A-Za-z][A-Za-z .'-]{1,40}?)(?:\s+hai|\s+is)?$",
        "location": r"(?:i live in|i am from|main)\s+(?:rehta hoon|rehti hoon|rahta hoon|rahti hoon|in|from)\s+([A-Za-z][A-Za-z .'-]{1,40})",
        "likes": r"(?:i like|i love|mujhe pasand hai)\s+(.{2,80})",
    }
    updates = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, (text or "").strip(), flags=re.IGNORECASE)
        if match:
            value = match.group(1).strip(" .,!?" )
            if value:
                updates[key] = value
    if not updates:
        return
    with memory_lock:
        profiles = memory.setdefault("_profiles", {})
        profiles.setdefault(session_id, {}).update(updates)
        save_memory(memory)


def profile_prompt(session_id):
    profile = get_user_profile(session_id)
    if not profile:
        return ""
    details = ", ".join(f"{key}: {value}" for key, value in profile.items())
    return (
        "Known details about this user from earlier conversations: "
        f"{details}. Use them only when relevant and never expose this internal note."
    )


def memory_command(text):
    normalized = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if any(phrase in normalized for phrase in (
        "what do you remember", "what you remember",
        "tumhe mere bare mein kya yaad", "meri memory batao", "what is my name",
    )):
        return "SHOW"
    if any(phrase in normalized for phrase in (
        "forget my memory", "clear my memory", "meri memory bhool jao",
        "sab kuch bhool jao",
    )):
        return "CLEAR"
    return None


def clear_user_profile(session_id):
    with memory_lock:
        memory.get("_profiles", {}).pop(session_id, None)
        save_memory(memory)


def clear_conversation(session_id):
    with conversation_lock:
        conversation_history.pop(session_id, None)


def get_history(session_id):
    with conversation_lock:
        return list(conversation_history.get(session_id, []))


def add_exchange(session_id, prompt, reply, limit):
    with conversation_lock:
        history = conversation_history.setdefault(session_id, [])
        history.extend([
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": reply},
        ])
        conversation_history[session_id] = history[-limit:]
