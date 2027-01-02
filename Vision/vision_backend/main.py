
import os
import sqlite3
import json
import hmac
import hashlib
import base64
import time
import uuid

from contextlib import closing
from datetime import datetime, timezone

import requests
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from groq import Groq


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.getenv("VISION_DB_PATH", os.path.join(BASE_DIR, "vision.db"))

GROQ_KEY = os.getenv("GROQ_API_KEY")
TAVILY_KEY = os.getenv("TAVILY_API_KEY")

API_USERNAME = os.getenv("VISION_API_USERNAME", "")
API_PASSWORD = os.getenv("VISION_API_PASSWORD", "")
TOKEN_SECRET = os.getenv("VISION_API_TOKEN_SECRET", "")

TOKEN_LIFETIME = 12 * 60 * 60

client = Groq(api_key=GROQ_KEY) if GROQ_KEY else None

app = FastAPI(title="Vision Shared API", version="2.0.0")

bearer_scheme = HTTPBearer(auto_error=False)

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "VISION_CORS_ORIGINS",
        "http://127.0.0.1:5000,http://localhost:5000"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class CreateChat(BaseModel):
    title: str = Field(default="New chat", max_length=100)


class SendMessage(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

def db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)

    connection = sqlite3.connect(DB_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def now():
    return datetime.now(timezone.utc).isoformat()


def init_db():
    with closing(db()) as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(chat_id) REFERENCES chats(id)
            );
        """)
        con.commit()


@app.on_event("startup")
def startup():
    init_db()


# --------------------------------------------------
# TOKEN AUTHENTICATION
# --------------------------------------------------

def encode_token(payload: dict) -> str:
    raw = json.dumps(
        payload,
        separators=(",", ":")
    ).encode("utf-8")

    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def create_access_token(username: str) -> str:
    payload = {
        "sub": username,
        "exp": int(time.time()) + TOKEN_LIFETIME
    }

    encoded = encode_token(payload)

    signature = hmac.new(
        TOKEN_SECRET.encode("utf-8"),
        encoded.encode("utf-8"),
        hashlib.sha256
    ).digest()

    signed = base64.urlsafe_b64encode(signature).decode().rstrip("=")

    return f"{encoded}.{signed}"


def verify_access_token(token: str):
    try:
        encoded, supplied_signature = token.split(".", 1)

        expected_signature = hmac.new(
            TOKEN_SECRET.encode("utf-8"),
            encoded.encode("utf-8"),
            hashlib.sha256
        ).digest()

        expected = base64.urlsafe_b64encode(
            expected_signature
        ).decode().rstrip("=")

        if not hmac.compare_digest(supplied_signature, expected):
            return None

        padded = encoded + "=" * (-len(encoded) % 4)

        payload = json.loads(
            base64.urlsafe_b64decode(padded.encode()).decode()
        )

        if not isinstance(payload, dict):
            return None

        if not isinstance(payload.get("sub"), str):
            return None

        if not isinstance(payload.get("exp"), int):
            return None

        if payload["exp"] <= int(time.time()):
            return None

        return payload["sub"]

    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None


def require_mobile_token(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    username = verify_access_token(credentials.credentials)

    if not username:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return username


# --------------------------------------------------
# LOGIN
# --------------------------------------------------

@app.post("/auth/login")
def login(payload: LoginRequest):

    if not API_USERNAME or not API_PASSWORD or len(TOKEN_SECRET) < 32:
        raise HTTPException(
            status_code=503,
            detail="Mobile API authentication is not configured correctly."
        )

    valid_username = hmac.compare_digest(
        payload.username.encode("utf-8"),
        API_USERNAME.encode("utf-8")
    )

    valid_password = hmac.compare_digest(
        payload.password.encode("utf-8"),
        API_PASSWORD.encode("utf-8")
    )

    if not (valid_username and valid_password):
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    token = create_access_token(API_USERNAME)

    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_LIFETIME
    }


@app.get("/auth/me")
def auth_me(username: str = Depends(require_mobile_token)):
    return {
        "authenticated": True,
        "username": username
    }


# --------------------------------------------------
# SEARCH HELPERS
# --------------------------------------------------

def should_search(text: str) -> bool:
    terms = (
        "search", "latest", "current", "today", "news",
        "weather", "bitcoin", "stock", "who is",
        "what is", "aaj", "search karo"
    )

    return any(term in text.lower() for term in terms)


def requires_live_search(text: str) -> bool:
    terms = (
        "latest", "current", "today", "news", "weather",
        "aaj", "abhi", "is waqt", "current price", "today's"
    )

    return any(term in text.lower() for term in terms)


def web_search(query: str) -> tuple[str, list[dict]]:

    if not TAVILY_KEY:
        return "", []

    try:
        response = requests.post(
            "https://api.tavily.com/search",
            headers={
                "Authorization": f"Bearer {TAVILY_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "query": f"{query} {datetime.now(timezone.utc).date().isoformat()}",
                "search_depth": (
                    "advanced" if requires_live_search(query) else "basic"
                ),
                "max_results": (
                    8 if requires_live_search(query) else 5
                ),
                "include_answer": False,
                "topic": (
                    "news"
                    if any(
                        term in query.lower()
                        for term in ("news", "headlines", "khabar")
                    )
                    else "general"
                ),
                "time_range": (
                    "week"
                    if any(
                        term in query.lower()
                        for term in ("news", "headlines", "khabar")
                    )
                    else None
                ),
            },
            timeout=20,
        )

        response.raise_for_status()
        results = response.json().get("results", [])

        sources = [
            {
                "title": item.get("title", "Source"),
                "url": item.get("url", "")
            }
            for item in results
        ]

        context = "\n\n".join(
            f"{item.get('title', 'Source')}: "
            f"{item.get('content', '')}\n"
            f"URL: {item.get('url', '')}"
            for item in results
        )

        return context, sources

    except requests.RequestException:
        return "", []


# --------------------------------------------------
# AI RESPONSE
# --------------------------------------------------

def answer(question: str, previous: list[sqlite3.Row]) -> str:

    if not client:
        raise HTTPException(
            503,
            "GROQ_API_KEY is not configured on the server."
        )

    prompt = """You are VISION, a professional personal assistant.
Reply in natural Roman Hinglish unless the user clearly uses
only English or Devanagari Hindi. Use prior chat context.
Be concise, accurate, and never claim actions you did not perform.
For latest/current questions, rely on live search results rather
than pretrained knowledge; if the results do not verify the
timeframe, say current information could not be confirmed."""

    messages = [
        {"role": "system", "content": prompt}
    ]

    messages.extend(
        {
            "role": row["role"],
            "content": row["content"]
        }
        for row in previous[-12:]
    )

    context, sources = (
        web_search(question)
        if should_search(question)
        else ("", [])
    )

    if requires_live_search(question) and not context:
        return (
            "Sir, is waqt live web search available nahi hai, "
            "isliye main latest/current information verify nahi kar sakta. "
            "Tavily API key, internet connection aur search service "
            "check karke dobara try karein."
        )

    if context:
        messages.append({
            "role": "system",
            "content": (
                "Live web search results. Use them for current facts:\n"
                + context
            )
        })

    messages.append({
        "role": "user",
        "content": question
    })

    try:
        result = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=messages,
            temperature=0.7,
            max_completion_tokens=700
        )

        reply = (
            result.choices[0].message.content
            or "Mujhe response nahi mila."
        ).strip()

        if sources:
            reply += "\n\nSources:\n" + "\n".join(
                f"- {source['title']}: {source['url']}"
                for source in sources
            )

        return reply

    except Exception as exc:
        raise HTTPException(
            502,
            f"AI request failed: {exc}"
        ) from exc


# --------------------------------------------------
# PUBLIC HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "ok": True,
        "groq_configured": bool(GROQ_KEY),
        "search_configured": bool(TAVILY_KEY),
        "authentication": "enabled"
    }


# --------------------------------------------------
# PROTECTED CHAT ROUTES
# --------------------------------------------------

@app.get("/chats")
def list_chats(
    username: str = Depends(require_mobile_token)
):
    with closing(db()) as con:
        rows = con.execute(
            "SELECT * FROM chats ORDER BY updated_at DESC"
        ).fetchall()

    return [dict(row) for row in rows]


@app.post("/chats")
def create_chat(
    payload: CreateChat,
    username: str = Depends(require_mobile_token)
):
    chat_id = uuid.uuid4().hex
    created = now()

    with closing(db()) as con:
        con.execute(
            "INSERT INTO chats VALUES (?, ?, ?, ?)",
            (chat_id, payload.title, created, created)
        )
        con.commit()

    return {
        "id": chat_id,
        "title": payload.title,
        "created_at": created,
        "updated_at": created
    }


@app.get("/chats/{chat_id}/messages")
def messages(
    chat_id: str,
    username: str = Depends(require_mobile_token)
):
    with closing(db()) as con:
        chat = con.execute(
            "SELECT id FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()

        if not chat:
            raise HTTPException(404, "Chat not found")

        rows = con.execute(
            """
            SELECT role, content, created_at
            FROM messages
            WHERE chat_id = ?
            ORDER BY id
            """,
            (chat_id,)
        ).fetchall()

    return [dict(row) for row in rows]


@app.delete("/chats/{chat_id}")
def delete_chat(
    chat_id: str,
    username: str = Depends(require_mobile_token)
):
    with closing(db()) as con:
        chat = con.execute(
            "SELECT id FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()

        if not chat:
            raise HTTPException(404, "Chat not found")

        con.execute(
            "DELETE FROM messages WHERE chat_id = ?",
            (chat_id,)
        )

        con.execute(
            "DELETE FROM chats WHERE id = ?",
            (chat_id,)
        )

        con.commit()

    return {"success": True}


@app.post("/chats/{chat_id}/messages")
def send_message(
    chat_id: str,
    payload: SendMessage,
    username: str = Depends(require_mobile_token)
):
    with closing(db()) as con:
        chat = con.execute(
            "SELECT id FROM chats WHERE id = ?",
            (chat_id,)
        ).fetchone()

        if not chat:
            raise HTTPException(404, "Chat not found")

        previous = con.execute(
            """
            SELECT role, content
            FROM messages
            WHERE chat_id = ?
            ORDER BY id
            """,
            (chat_id,)
        ).fetchall()

        con.execute(
            """
            INSERT INTO messages
            (chat_id, role, content, created_at)
            VALUES (?, 'user', ?, ?)
            """,
            (chat_id, payload.content, now())
        )

        con.commit()

    reply = answer(payload.content, previous)
    timestamp = now()

    with closing(db()) as con:
        con.execute(
            """
            INSERT INTO messages
            (chat_id, role, content, created_at)
            VALUES (?, 'assistant', ?, ?)
            """,
            (chat_id, reply, timestamp)
        )

        con.execute(
            """
            UPDATE chats
            SET updated_at = ?,
                title = CASE
                    WHEN title = 'New chat' THEN ?
                    ELSE title
                END
            WHERE id = ?
            """,
            (timestamp, payload.content[:60], chat_id)
        )

        con.commit()

    return {
        "role": "assistant",
        "content": reply,
        "created_at": timestamp
    }
