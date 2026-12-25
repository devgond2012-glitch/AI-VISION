"""VISION AI Artificial Brain & Adaptive Explanation Engine."""

import re
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from ai_engine.visual_planner import (
    Scene3DSpec,
    detect_diagram_type,
    match_3d_scene,
)


@dataclass(frozen=True)
class ResponseModeSpec:
    id: str
    label: str
    badge: str
    description: str
    legacy_task_mode: str


RESPONSE_MODES: Dict[str, ResponseModeSpec] = {
    "AUTO": ResponseModeSpec(
        id="AUTO",
        label="Auto Brain",
        badge="AUTO",
        description="Automatically selects the best reasoning, teaching, and visual strategy.",
        legacy_task_mode="STANDARD",
    ),
    "QUICK_ANSWER": ResponseModeSpec(
        id="QUICK_ANSWER",
        label="Quick Answer",
        badge="QUICK",
        description="Direct, crisp answer for simple or factual questions.",
        legacy_task_mode="STANDARD",
    ),
    "DEEP_EXPLANATION": ResponseModeSpec(
        id="DEEP_EXPLANATION",
        label="Deep Explanation",
        badge="DEEP",
        description="Structured conceptual breakdown from first principles with examples and recap.",
        legacy_task_mode="REASONING",
    ),
    "VISUAL_LEARNING": ResponseModeSpec(
        id="VISUAL_LEARNING",
        label="Visual Learning",
        badge="VISUAL",
        description="Pairs clear explanations with diagrams, charts, or interactive 3D scenes.",
        legacy_task_mode="REASONING",
    ),
    "TUTOR_MODE": ResponseModeSpec(
        id="TUTOR_MODE",
        label="Tutor Mode",
        badge="TUTOR",
        description="Guided progressive teaching that adapts to your level and checks understanding.",
        legacy_task_mode="REASONING",
    ),
    "TECHNICAL_MODE": ResponseModeSpec(
        id="TECHNICAL_MODE",
        label="Technical Mode",
        badge="TECH",
        description="Deep engineering precision, architecture trade-offs, and runnable code.",
        legacy_task_mode="CODING",
    ),
    "RESEARCH_MODE": ResponseModeSpec(
        id="RESEARCH_MODE",
        label="Research Mode",
        badge="RESEARCH",
        description="Evidence-based synthesis separating verified facts, assumptions, and sources.",
        legacy_task_mode="RESEARCH",
    ),
    "PRACTICAL_MODE": ResponseModeSpec(
        id="PRACTICAL_MODE",
        label="Practical Mode",
        badge="PRACTICAL",
        description="Actionable real-world applications, step-by-step execution, and common pitfalls.",
        legacy_task_mode="STANDARD",
    ),
}


EXPLANATION_STYLES: Dict[str, str] = {
    "beginner": "Simple everyday language, zero unexplained jargon, gentle pacing.",
    "step_by_step": "Numbered logical steps where each step builds cleanly on the previous one.",
    "real_world": "Concrete real-world examples and observable everyday situations.",
    "analogy": "Memorable analogy mapping an unfamiliar concept to something intuitive.",
    "scientific": "First-principles mechanisms, cause-and-effect, units, and empirical accuracy.",
    "technical_deep": "Internal architecture, edge cases, complexity, and implementation details.",
    "visual": "Spatial/structural framing paired with a Mermaid diagram, chart, or 3D scene.",
    "comparison": "Side-by-side comparison table highlighting key differences and trade-offs.",
    "practical": "Hands-on usage, runnable code or workflow, and common mistakes to avoid.",
    "exam_oriented": "Crisp definitions, key formulas, bullet points, and high-yield exam takeaways.",
}


@dataclass
class SessionTopicState:
    current_topic: str = ""
    knowledge_level: str = "intermediate"
    preferred_language: str = "hinglish"
    last_mode: str = "AUTO"
    last_styles: List[str] = field(default_factory=list)
    depth_level: int = 1
    updated_at: float = field(default_factory=time.time)


_state_lock = threading.Lock()
_session_states: Dict[str, SessionTopicState] = {}


def get_session_state(session_id: str) -> SessionTopicState:
    key = str(session_id or "default").strip() or "default"
    with _state_lock:
        state = _session_states.get(key)
        if state is None:
            state = SessionTopicState()
            _session_states[key] = state
        return SessionTopicState(
            current_topic=state.current_topic,
            knowledge_level=state.knowledge_level,
            preferred_language=state.preferred_language,
            last_mode=state.last_mode,
            last_styles=list(state.last_styles),
            depth_level=state.depth_level,
            updated_at=state.updated_at,
        )


def clear_session_state(session_id: str) -> None:
    key = str(session_id or "default").strip() or "default"
    with _state_lock:
        _session_states.pop(key, None)


def _update_session_state(session_id: str, **updates) -> None:
    key = str(session_id or "default").strip() or "default"
    with _state_lock:
        state = _session_states.setdefault(key, SessionTopicState())
        for attr, val in updates.items():
            if hasattr(state, attr):
                setattr(state, attr, val)
        state.updated_at = time.time()


def detect_language_preference(prompt: str) -> str:
    """Detect English, Hindi (Devanagari), or Roman Hinglish."""
    text = (prompt or "").strip()
    if not text:
        return "hinglish"
    if re.search(r"[\u0900-\u097F]", text):
        return "hindi"
    hinglish_markers = (
        "kya", "kaise", "kyun", "samjhao", "batao", "bataiye", "mujhe", "mera",
        "aur", "nahi", "haan", "theek", "karo", "karna", "hota", "hai", "mein",
        "seekho", "sikhao", "aasaan", "asaan", "udahar", "banao", "dikhao",
    )
    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    if words.intersection(hinglish_markers):
        return "hinglish"
    return "english"


def detect_knowledge_level(prompt: str, current_level: str = "intermediate") -> str:
    lower = (prompt or "").lower()
    if any(k in lower for k in (
        "eli5", "beginner", "simple", "easier", "aasaan", "basic", "from scratch",
        "like i'm 5", "like i am 5", "bachon", "shuru se",
    )):
        return "beginner"
    if any(k in lower for k in (
        "advanced", "deeply", "deep dive", "internals", "proof", "derive",
        "time complexity", "production", "architecture", "theorem", "rigorous",
    )):
        return "advanced"
    return current_level


def detect_follow_up_intent(prompt: str, has_previous_topic: bool) -> str:
    """Identify whether the user is continuing or pivoting on the active topic."""
    if not has_previous_topic:
        return "new_topic"
    lower = (prompt or "").lower().strip()
    if any(k in lower for k in (
        "more deeply", "deeper", "in detail", "aur detail", "aur gehrai",
        "expand", "elaborate", "advanced",
    )):
        return "deepen"
    if any(k in lower for k in (
        "easier", "simpler", "simplify", "aasaan", "simple mein",
        "didn't understand", "samajh nahi", "eli5",
    )):
        return "simplify"
    if any(k in lower for k in (
        "real-world example", "real world example", "example", "udahar",
        "practical example", "use case",
    )):
        return "example"
    if any(k in lower for k in (
        "show me how", "visualize", "diagram", "draw", "3d", "animation",
        "dikhao", "chitra", "graph",
    )):
        return "visualize"
    if any(k in lower for k in (
        "step by step", "step-by-step", "steps", "kaise kaam karta", "how does it work",
    )) and len(lower.split()) <= 10:
        return "step_by_step"

    # Short pronoun-based follow-ups ("explain it", "why?", "how?", "iska matlab?")
    words = lower.split()
    if len(words) <= 7 and any(
        pron in words for pron in ("it", "this", "that", "iska", "isko", "ye", "yeh", "why", "how")
    ):
        return "follow_up"
    return "new_topic"


def extract_topic(prompt: str) -> str:
    """Extract a concise topic label from the user's prompt."""
    text = re.sub(r"\s+", " ", (prompt or "").strip())
    # Strip common question prefixes for a cleaner topic label
    cleaned = re.sub(
        r"^(?:please\s+)?(?:can you\s+)?(?:explain|what is|what are|how does|how do|why does|"
        r"tell me about|teach me|define|compare|describe|show me)\s+",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip(" ?.!:,")
    if not cleaned:
        cleaned = text.strip(" ?.!:,")
    return cleaned[:90]


@dataclass(frozen=True)
class BrainPlan:
    intent: str
    why_asking: str
    topic: str
    follow_up_intent: str
    complexity: str
    response_mode: str
    explanation_styles: List[str]
    language: str
    knowledge_level: str
    use_structured_teaching: bool
    needs_diagram: bool
    diagram_type: Optional[str]
    needs_3d: bool
    scene_3d: Optional[Scene3DSpec]
    needs_chart: bool
    needs_image: bool
    image_prompt: Optional[str]
    confidence_note: str

    def to_meta_dict(self) -> dict:
        return {
            "intent": self.intent,
            "topic": self.topic,
            "follow_up_intent": self.follow_up_intent,
            "complexity": self.complexity,
            "response_mode": self.response_mode,
            "explanation_styles": self.explanation_styles,
            "language": self.language,
            "knowledge_level": self.knowledge_level,
            "needs_diagram": self.needs_diagram,
            "diagram_type": self.diagram_type,
            "needs_3d": self.needs_3d,
            "scene_3d": self.scene_3d.to_dict() if self.scene_3d else None,
            "needs_chart": self.needs_chart,
            "needs_image": self.needs_image,
            "image_prompt": self.image_prompt,
        }


class BrainAnalyzer:
    """Decomposes user queries into an adaptive reasoning & explanation plan."""

    @classmethod
    def analyze(
        cls,
        prompt: str,
        session_id: str = "default",
        requested_mode: Optional[str] = None,
        legacy_task_mode: Optional[str] = None,
        deep_thinking: bool = False,
        concise_response: bool = False,
    ) -> BrainPlan:
        state = get_session_state(session_id)
        lower = (prompt or "").lower().strip()
        language = detect_language_preference(prompt)
        follow_up = detect_follow_up_intent(prompt, bool(state.current_topic))

        if follow_up != "new_topic" and state.current_topic:
            topic = state.current_topic
        else:
            topic = extract_topic(prompt)

        knowledge_level = detect_knowledge_level(prompt, state.knowledge_level)
        if follow_up == "simplify":
            knowledge_level = "beginner"
        elif follow_up == "deepen":
            knowledge_level = "advanced"

        # Classify complexity
        word_count = len(lower.split())
        is_factual_lookup = bool(re.match(
            r"^(?:what is the |who is |when was |when did |where is |how many |how much )",
            lower,
        )) and word_count <= 9
        is_explanation_query = (not is_factual_lookup) and any(k in lower for k in (
            "explain", "how does", "how do", "why", "samjhao", "kaise", "what is",
            "difference between", "compare", "teach", "derive", "prove", "architecture",
        ))
        is_simple_fact = (
            word_count <= 7
            and not is_explanation_query
            and follow_up == "new_topic"
            and not deep_thinking
        )
        if concise_response or is_simple_fact:
            complexity = "simple"
        elif deep_thinking or word_count > 18 or any(k in lower for k in (
            "architecture", "quantum", "thermodynamics", "photosynthesis", "backpropagation",
            "relativity", "algorithm", "compare", "step by step", "deep", "proof",
        )):
            complexity = "complex"
        else:
            complexity = "moderate"

        # Determine response mode (manual override > legacy mode > auto)
        normalized_req = str(requested_mode or "AUTO").strip().upper()
        if normalized_req in RESPONSE_MODES and normalized_req != "AUTO":
            mode = normalized_req
        elif legacy_task_mode and str(legacy_task_mode).upper() != "STANDARD":
            legacy_map = {
                "REASONING": "DEEP_EXPLANATION",
                "RESEARCH": "RESEARCH_MODE",
                "CODING": "TECHNICAL_MODE",
            }
            mode = legacy_map.get(str(legacy_task_mode).upper(), "AUTO")
        else:
            mode = cls._select_auto_mode(lower, complexity, follow_up, deep_thinking)

        # Select explanation styles
        styles = cls._select_styles(lower, mode, follow_up, knowledge_level)

        # Multimodal content planning
        scene_3d = None
        needs_3d = False
        explicit_3d = any(k in lower for k in ("3d", "simulation", "interactive model", "orbit", "molecule"))
        if mode == "VISUAL_LEARNING" or follow_up == "visualize" or explicit_3d or is_explanation_query:
            scene_3d = match_3d_scene(prompt, topic)
            needs_3d = scene_3d is not None and (
                mode == "VISUAL_LEARNING"
                or follow_up == "visualize"
                or explicit_3d
                or any(k in lower for k in (
                    "solar system", "planet", "atom", "molecule", "cell", "mitochondria",
                    "wave", "gear", "network architecture", "microservice",
                ))
            )

        diagram_type = detect_diagram_type(prompt)
        needs_diagram = bool(
            diagram_type
            or mode == "VISUAL_LEARNING"
            or follow_up == "visualize"
            or any(k in lower for k in ("how does", "process", "cycle", "photosynthesis", "workflow", "architecture"))
        )
        if needs_diagram and not diagram_type:
            diagram_type = "flowchart"

        needs_chart = any(k in lower for k in (
            "chart", "plot", "bar graph", "line graph", "pie chart", "statistics", "trend", "distribution",
        ))

        explicit_image_with_explain = any(k in lower for k in (
            "with image", "image ke sath", "photo ke sath", "chitra ke sath",
            "illustration", "visual", "show me", "dikhao", "diagram",
        ))
        visualizable_topic = any(k in lower for k in (
            "photosynthesis", "solar system", "heart", "brain", "cell", "atom", "molecule",
            "volcano", "engine", "earth", "black hole", "dna", "gravity", "water cycle",
            "mitochondria", "neuron", "planet", "galaxy", "ecosystem", "rocket",
        ))
        needs_image = (
            not concise_response
            and (
                mode == "VISUAL_LEARNING"
                or follow_up == "visualize"
                or explicit_image_with_explain
                or (is_explanation_query and visualizable_topic)
            )
        )
        image_prompt = (
            f"Clean educational scientific illustration explaining {topic}, "
            "clear visual structure, high contrast modern academic diagram style, no cluttered text"
            if needs_image and topic
            else None
        )

        # Determine intent & why user is asking
        intent = cls._classify_intent(lower, follow_up)
        why_asking = cls._infer_goal(mode, follow_up, knowledge_level)
        use_structured = (
            mode in ("DEEP_EXPLANATION", "TUTOR_MODE", "VISUAL_LEARNING")
            or (complexity == "complex" and not concise_response)
        )

        # Persist topic & preference state
        depth = state.depth_level
        if follow_up == "deepen":
            depth = min(3, depth + 1)
        elif follow_up == "simplify":
            depth = 1
        elif follow_up == "new_topic":
            depth = 1

        _update_session_state(
            session_id,
            current_topic=topic,
            knowledge_level=knowledge_level,
            preferred_language=language,
            last_mode=mode,
            last_styles=styles,
            depth_level=depth,
        )

        return BrainPlan(
            intent=intent,
            why_asking=why_asking,
            topic=topic,
            follow_up_intent=follow_up,
            complexity=complexity,
            response_mode=mode,
            explanation_styles=styles,
            language=language,
            knowledge_level=knowledge_level,
            use_structured_teaching=use_structured,
            needs_diagram=needs_diagram and not concise_response,
            diagram_type=diagram_type if (needs_diagram and not concise_response) else None,
            needs_3d=needs_3d and not concise_response,
            scene_3d=scene_3d if (needs_3d and not concise_response) else None,
            needs_chart=needs_chart and not concise_response,
            needs_image=needs_image,
            image_prompt=image_prompt,
            confidence_note="Verify claims against retrieved sources or established principles; flag uncertainty.",
        )

    @staticmethod
    def _select_auto_mode(lower: str, complexity: str, follow_up: str, deep_thinking: bool) -> str:
        if follow_up == "visualize" or any(k in lower for k in ("diagram", "flowchart", "3d", "visualize", "mind map", "chart")):
            return "VISUAL_LEARNING"
        if re.search(r"\b(?:code|python|javascript|flask|bug|error|api|sql|regex|function|class|async|await)\b", lower):
            return "TECHNICAL_MODE"
        if any(k in lower for k in ("research", "latest", "compare", "evidence", "sources", "study", "paper")):
            return "RESEARCH_MODE"
        if any(k in lower for k in ("exam", "mcq", "quiz", "tutor", "teach me", "sikhao", "practice")):
            return "TUTOR_MODE"
        if any(k in lower for k in ("how to use", "practical", "build", "implement", "real-world", "project")):
            return "PRACTICAL_MODE"
        if complexity == "simple" and not deep_thinking:
            return "QUICK_ANSWER"
        if complexity == "complex" or follow_up == "deepen" or deep_thinking:
            return "DEEP_EXPLANATION"
        return "AUTO"

    @staticmethod
    def _select_styles(lower: str, mode: str, follow_up: str, level: str) -> List[str]:
        styles: List[str] = []
        if level == "beginner" or follow_up == "simplify":
            styles.extend(["beginner", "analogy"])
        if follow_up == "example" or mode == "PRACTICAL_MODE":
            styles.extend(["real_world", "practical"])
        if follow_up == "step_by_step" or mode in ("DEEP_EXPLANATION", "TUTOR_MODE"):
            styles.append("step_by_step")
        if mode == "VISUAL_LEARNING" or follow_up == "visualize":
            styles.append("visual")
        if mode == "TECHNICAL_MODE" or level == "advanced":
            styles.append("technical_deep")
        if any(k in lower for k in ("compare", "vs", "difference", "versus")):
            styles.append("comparison")
        if any(k in lower for k in ("exam", "marks", "revision", "syllabus", "jee", "neet", "upsc")):
            styles.append("exam_oriented")
        if any(k in lower for k in ("physics", "chemistry", "biology", "science", "photosynthesis", "quantum", "gravity")):
            styles.append("scientific")
        if not styles:
            styles.append("step_by_step" if mode != "QUICK_ANSWER" else "real_world")
        # Deduplicate preserving order
        seen = set()
        return [s for s in styles if not (s in seen or seen.add(s))]

    @staticmethod
    def _classify_intent(lower: str, follow_up: str) -> str:
        if follow_up != "new_topic":
            return f"contextual_{follow_up}"
        if any(k in lower for k in ("code", "bug", "implement", "function", "script")):
            return "coding_and_engineering"
        if any(k in lower for k in ("solve", "calculate", "equation", "derive", "math")):
            return "mathematical_reasoning"
        if any(k in lower for k in ("explain", "what is", "how does", "why", "samjhao")):
            return "conceptual_learning"
        if any(k in lower for k in ("compare", "vs", "difference")):
            return "comparative_analysis"
        return "general_assistance"

    @staticmethod
    def _infer_goal(mode: str, follow_up: str, level: str) -> str:
        if follow_up == "deepen":
            return "User wants deeper mechanistic or technical understanding of the current topic."
        if follow_up == "simplify":
            return "User found the topic dense and needs an intuitive, jargon-free explanation."
        if follow_up == "example":
            return "User wants a concrete real-world application of the current topic."
        if follow_up == "visualize":
            return "User wants a visual diagram, chart, or 3D model to grasp how the topic works."
        return f"Deliver a {level}-appropriate {mode.lower().replace('_', ' ')} response."


def build_brain_directive(plan: BrainPlan) -> str:
    """Build a concise, high-signal system directive from a BrainPlan."""
    mode_spec = RESPONSE_MODES.get(plan.response_mode, RESPONSE_MODES["AUTO"])
    style_notes = "; ".join(
        f"{name}: {EXPLANATION_STYLES[name]}"
        for name in plan.explanation_styles
        if name in EXPLANATION_STYLES
    )
    lines = [
        "=== VISION ARTIFICIAL BRAIN & EXPLANATION PLAN ===",
        f"Active Topic: {plan.topic or 'General query'} (Follow-up state: {plan.follow_up_intent})",
        f"Response Mode: {mode_spec.label} ({mode_spec.id}) — {mode_spec.description}",
        f"Target Knowledge Level: {plan.knowledge_level} | Language: {plan.language}",
        f"User Goal: {plan.why_asking}",
        f"Explanation Styles: {style_notes}",
    ]

    if plan.follow_up_intent != "new_topic":
        lines.append(
            f"CONTEXT CONTINUITY: Continue seamlessly from the active topic '{plan.topic}' without resetting to zero."
        )

    if plan.use_structured_teaching:
        lines.append(
            "Adaptive Structure (use relevant sections naturally, skip what doesn't fit): "
            "What is it? -> Why does it matter? -> How does it work? (Step-by-step) -> "
            "Real-world example -> Visual representation -> Common mistakes -> Short recap."
        )
    elif plan.response_mode == "QUICK_ANSWER":
        lines.append("Keep the answer direct, accurate, and concise without unnecessary scaffolding.")

    if plan.needs_diagram:
        lines.append(
            f"Visual Diagram: Include a clean ```mermaid {plan.diagram_type or 'flowchart'}``` block "
            "with short readable node labels (quote labels with parentheses/special chars) when it clarifies the concept."
        )
    if plan.needs_chart:
        lines.append(
            'Interactive Chart: If quantitative data helps, include a ```vision-chart``` JSON block: '
            '{"type":"bar|line","title":"...","labels":[...],"values":[...]}.'
        )
    if plan.needs_3d and plan.scene_3d:
        lines.append(
            f"3D Interactive Scene Matched: '{plan.scene_3d.title}' (id: {plan.scene_3d.id}) will be rendered alongside your explanation. "
            "Reference its interactive hotspots/controls naturally; do not invent raw Three.js code."
        )

    lines.append(
        "Self-Check Rules: Never expose hidden chain-of-thought. Separate verified facts from assumptions, "
        "use LaTeX ($...$ / $$...$$) for math equations, and keep explanations clear and verifiable."
    )
    return "\n".join(lines)


class ResponseEvaluator:
    """Deterministic post-generation verification and metadata enrichment."""

    @staticmethod
    def evaluate(reply: str, plan: BrainPlan, sources: Optional[list] = None) -> dict:
        text = (reply or "").strip()
        has_mermaid = "```mermaid" in text
        has_chart = "```vision-chart" in text
        has_math = ("$$" in text) or bool(re.search(r"\$[^$\n]+\$", text))
        has_code = "```" in text and not (has_mermaid and text.count("```") == 2)
        word_count = len(text.split())

        meta = plan.to_meta_dict()
        meta.update({
            "word_count": word_count,
            "has_mermaid": has_mermaid,
            "has_chart": has_chart,
            "has_math": has_math,
            "has_code": has_code,
            "sources_count": len(sources or []),
        })
        return meta


def list_response_modes() -> List[dict]:
    return [asdict(mode) for mode in RESPONSE_MODES.values()]
