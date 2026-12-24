import math
import re
import threading
import uuid
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

_STOP_WORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "when", "where", "which", "how",
    "can", "will", "into", "about", "your", "you", "our", "all", "any", "use",
})

_index_lock = threading.Lock()
_session_chunks: Dict[str, List["DocumentChunkItem"]] = {}
_last_context_plans: Dict[str, dict] = {}


@dataclass(frozen=True)
class DocumentChunkItem:
    id: str
    session_id: str
    source_name: str
    chunk_index: int
    total_chunks: int
    section_ref: str
    content: str
    token_estimate: int


@dataclass(frozen=True)
class ScoredDocumentChunk:
    chunk: DocumentChunkItem
    score: float


@dataclass(frozen=True)
class ContextPlan:
    selected_history: List[dict]
    rolling_summary: Optional[str]
    retrieved_chunks: List[ScoredDocumentChunk]
    estimated_used_tokens: int
    budget_tokens: int
    omitted_history_count: int
    total_indexed_chunks: int

    @property
    def utilization_percent(self) -> int:
        if self.budget_tokens <= 0:
            return 0
        pct = int((self.estimated_used_tokens * 100) / self.budget_tokens)
        return max(0, min(100, pct))

    def to_dict(self) -> dict:
        return {
            "estimated_used_tokens": self.estimated_used_tokens,
            "budget_tokens": self.budget_tokens,
            "utilization_percent": self.utilization_percent,
            "omitted_history_count": self.omitted_history_count,
            "selected_history_count": len(self.selected_history),
            "rolling_summary": self.rolling_summary,
            "total_indexed_chunks": self.total_indexed_chunks,
            "retrieved_chunks": [
                {
                    "id": item.chunk.id,
                    "source_name": item.chunk.source_name,
                    "chunk_index": item.chunk.chunk_index,
                    "total_chunks": item.chunk.total_chunks,
                    "section_ref": item.chunk.section_ref,
                    "token_estimate": item.chunk.token_estimate,
                    "score": round(item.score, 3),
                    "preview": item.chunk.content[:180],
                }
                for item in self.retrieved_chunks
            ],
        }


def estimate_tokens(text: str) -> int:
    if not text or not text.strip():
        return 0
    return max(1, (len(text) + 3) // 4)


def _tokenize(text: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9_]+", (text or "").lower())
    return [tok for tok in tokens if len(tok) >= 2 and tok not in _STOP_WORDS]


def chunk_text(
    session_id: str,
    source_name: str,
    text: str,
    chunk_size_chars: int = 1800,
    overlap_chars: int = 220,
) -> List[DocumentChunkItem]:
    """Split large documents into overlapping chunks while preserving line references."""
    clean = (text or "").strip()
    if not clean:
        return []
    safe_chunk_size = max(400, min(8000, int(chunk_size_chars)))
    safe_overlap = max(0, min(safe_chunk_size // 3, int(overlap_chars)))
    raw_slices = []

    cursor = 0
    line_counter = 1
    while cursor < len(clean):
        end = min(len(clean), cursor + safe_chunk_size)
        if end < len(clean):
            last_newline = clean.rfind("\n", cursor, end)
            if last_newline > cursor + (safe_chunk_size // 2):
                end = last_newline + 1
            else:
                last_space = clean.rfind(" ", cursor, end)
                if last_space > cursor + (safe_chunk_size // 2):
                    end = last_space + 1

        slice_text = clean[cursor:end].strip()
        lines_in_slice = slice_text.count("\n") + 1
        section_ref = f"Lines {line_counter}–{line_counter + lines_in_slice - 1}"
        if slice_text:
            raw_slices.append((section_ref, slice_text))
        if end >= len(clean):
            break
        next_cursor = max(cursor + 1, end - safe_overlap)
        line_counter += clean[cursor:next_cursor].count("\n")
        cursor = next_cursor

    total = len(raw_slices)
    return [
        DocumentChunkItem(
            id=uuid.uuid4().hex,
            session_id=session_id,
            source_name=source_name,
            chunk_index=idx,
            total_chunks=total,
            section_ref=section_ref,
            content=slice_text,
            token_estimate=estimate_tokens(slice_text),
        )
        for idx, (section_ref, slice_text) in enumerate(raw_slices)
    ]


def retrieve_relevant_chunks(
    query: str,
    chunks: List[DocumentChunkItem],
    top_k: int = 4,
) -> List[ScoredDocumentChunk]:
    if not chunks or top_k <= 0:
        return []
    terms = _tokenize(query)
    if not terms:
        return [ScoredDocumentChunk(chunk=c, score=1.0) for c in chunks[:top_k]]

    scored: List[ScoredDocumentChunk] = []
    for chunk in chunks:
        hay = chunk.content.lower()
        source_lower = chunk.source_name.lower()
        hits = 0.0
        for term in terms:
            if term in hay:
                hits += 2.0
            if term in source_lower:
                hits += 1.5
        score = hits / float(len(terms))
        scored.append(ScoredDocumentChunk(chunk=chunk, score=score))

    scored.sort(key=lambda item: (-item.score, item.chunk.chunk_index))
    return scored[:top_k]


def build_rolling_summary(older_messages: List[dict], max_chars: int = 1200) -> Optional[str]:
    valid = [
        m for m in older_messages
        if isinstance(m, dict) and str(m.get("content", "")).strip()
    ]
    if not valid:
        return None
    lines = [f"Rolling summary of {len(valid)} earlier turn(s):"]
    current_len = len(lines[0])
    for msg in valid[-14:]:
        role_label = "User" if msg.get("role") == "user" else "Vision AI"
        snippet = str(msg.get("content", "")).replace("\n", " ").strip()[:120]
        line = f"- {role_label}: {snippet}"
        if current_len + len(line) + 1 > max_chars:
            break
        lines.append(line)
        current_len += len(line) + 1
    return "\n".join(lines).strip()


def build_context_plan(
    prompt: str,
    full_history: List[dict],
    indexed_chunks: List[DocumentChunkItem],
    existing_summary: Optional[str] = None,
    budget_tokens: int = 24_000,
    top_k: int = 4,
) -> ContextPlan:
    valid_history = [
        m for m in full_history
        if isinstance(m, dict) and str(m.get("content", "")).strip()
    ]
    prompt_tokens = estimate_tokens(prompt)
    retrieved = retrieve_relevant_chunks(prompt, indexed_chunks, top_k=top_k)
    chunk_tokens = sum(item.chunk.token_estimate for item in retrieved)
    reserved_tokens = prompt_tokens + chunk_tokens + 600
    remaining_budget = max(512, budget_tokens - reserved_tokens)

    selected: List[dict] = []
    history_tokens = 0
    for msg in reversed(valid_history):
        msg_tokens = estimate_tokens(str(msg.get("content", "")))
        if history_tokens + msg_tokens > remaining_budget and selected:
            break
        selected.append(msg)
        history_tokens += msg_tokens
    selected.reverse()

    omitted_count = max(0, len(valid_history) - len(selected))
    rolling = existing_summary
    if omitted_count > 0 and not rolling:
        rolling = build_rolling_summary(valid_history[:omitted_count])

    summary_tokens = estimate_tokens(rolling or "")
    used_tokens = prompt_tokens + chunk_tokens + history_tokens + summary_tokens

    return ContextPlan(
        selected_history=selected,
        rolling_summary=rolling,
        retrieved_chunks=retrieved,
        estimated_used_tokens=used_tokens,
        budget_tokens=budget_tokens,
        omitted_history_count=omitted_count,
        total_indexed_chunks=len(indexed_chunks),
    )


def index_session_document(session_id: str, source_name: str, text: str) -> List[DocumentChunkItem]:
    chunks = chunk_text(session_id=session_id, source_name=source_name, text=text)
    with _index_lock:
        existing = [
            c for c in _session_chunks.get(session_id, [])
            if c.source_name != source_name
        ]
        existing.extend(chunks)
        _session_chunks[session_id] = existing[-200:]
    return chunks


def get_session_chunks(session_id: str) -> List[DocumentChunkItem]:
    with _index_lock:
        return list(_session_chunks.get(session_id, []))


def clear_session_chunks(session_id: str) -> None:
    with _index_lock:
        _session_chunks.pop(session_id, None)
        _last_context_plans.pop(session_id, None)


def record_context_plan(session_id: str, plan: ContextPlan) -> dict:
    payload = plan.to_dict()
    with _index_lock:
        _last_context_plans[session_id] = payload
    return payload


def get_last_context_plan(session_id: str) -> Optional[dict]:
    with _index_lock:
        return _last_context_plans.get(session_id)
