from dataclasses import asdict, dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class TaskExecutionMode:
    id: str
    label: str
    badge: str
    description: str


@dataclass(frozen=True)
class EmotionalTone:
    id: str
    label: str
    pitch_multiplier: float
    rate_multiplier: float
    style_guidance: str


@dataclass(frozen=True)
class VisionAgentSpec:
    id: str
    name: str
    responsibility: str
    preferred_mode: str
    allowed_tools: List[str]
    context_budget_tokens: int
    permission_boundary: str
    system_directives: str


@dataclass(frozen=True)
class RoutingDecision:
    agent: VisionAgentSpec
    effective_task_mode: str
    use_deep_thinking: bool
    rationale: str


TASK_EXECUTION_MODES: Dict[str, TaskExecutionMode] = {
    "STANDARD": TaskExecutionMode(
        id="STANDARD",
        label="Standard",
        badge="CHAT",
        description="Balanced fast response with automatic routing.",
    ),
    "REASONING": TaskExecutionMode(
        id="REASONING",
        label="Reasoning",
        badge="REASON",
        description="Decomposes objectives, constraints, steps, verification, and confidence.",
    ),
    "RESEARCH": TaskExecutionMode(
        id="RESEARCH",
        label="Research",
        badge="RESEARCH",
        description="Structured source synthesis, fact vs assumption separation, and citations.",
    ),
    "CODING": TaskExecutionMode(
        id="CODING",
        label="Coding",
        badge="CODE",
        description="Architecture analysis, bug detection, tests, and diff-safe verification.",
    ),
}


EMOTIONAL_TONES: Dict[str, EmotionalTone] = {
    "PROFESSIONAL": EmotionalTone(
        id="PROFESSIONAL",
        label="Professional",
        pitch_multiplier=1.0,
        rate_multiplier=1.0,
        style_guidance="Clear, balanced, objective, and structured.",
    ),
    "FRIENDLY": EmotionalTone(
        id="FRIENDLY",
        label="Friendly",
        pitch_multiplier=1.06,
        rate_multiplier=1.03,
        style_guidance="Warm, approachable, and conversational.",
    ),
    "CALM": EmotionalTone(
        id="CALM",
        label="Calm",
        pitch_multiplier=0.94,
        rate_multiplier=0.90,
        style_guidance="Measured, steady, and reassuring.",
    ),
    "ENCOURAGING": EmotionalTone(
        id="ENCOURAGING",
        label="Encouraging",
        pitch_multiplier=1.08,
        rate_multiplier=1.02,
        style_guidance="Supportive, constructive, and motivating.",
    ),
    "EMPATHETIC": EmotionalTone(
        id="EMPATHETIC",
        label="Empathetic",
        pitch_multiplier=0.95,
        rate_multiplier=0.92,
        style_guidance="Gentle, attentive, and respectful without assuming emotions.",
    ),
    "SERIOUS": EmotionalTone(
        id="SERIOUS",
        label="Serious",
        pitch_multiplier=0.92,
        rate_multiplier=0.96,
        style_guidance="Direct, precise, and sober for critical topics.",
    ),
    "CURIOUS": EmotionalTone(
        id="CURIOUS",
        label="Curious",
        pitch_multiplier=1.07,
        rate_multiplier=1.02,
        style_guidance="Inquisitive, exploratory, and analytical.",
    ),
    "CONFIDENT": EmotionalTone(
        id="CONFIDENT",
        label="Confident",
        pitch_multiplier=0.98,
        rate_multiplier=1.04,
        style_guidance="Decisive, concise, and grounded in verified evidence.",
    ),
    "FOCUSED": EmotionalTone(
        id="FOCUSED",
        label="Focused",
        pitch_multiplier=0.99,
        rate_multiplier=1.06,
        style_guidance="Minimal filler, high-density technical execution.",
    ),
}


AUTO_ORCHESTRATOR = VisionAgentSpec(
    id="auto",
    name="Vision AI Orchestrator",
    responsibility="Decomposes objectives, classifies complexity, selects specialized Vision AI agents, and validates results.",
    preferred_mode="STANDARD",
    allowed_tools=["calculator", "workspace_inspector", "memory_retriever", "document_rag"],
    context_budget_tokens=24_000,
    permission_boundary="Requires explicit user approval before external actions or destructive changes.",
    system_directives="Understand objective, select domain rigor, verify facts, and state confidence concisely.",
)


SPECIALIZED_AGENTS: List[VisionAgentSpec] = [
    VisionAgentSpec(
        id="research",
        name="Research Agent",
        responsibility="Multi-source comparison, source citations, outdated info checks, and fact vs assumption separation.",
        preferred_mode="RESEARCH",
        allowed_tools=["web_research", "document_rag"],
        context_budget_tokens=32_000,
        permission_boundary="Read-only research; never invents citations when live web search is unconfigured.",
        system_directives="Separate verified evidence from assumptions. Mark live web gaps explicitly.",
    ),
    VisionAgentSpec(
        id="coding",
        name="Coding Agent",
        responsibility="Multi-file source reading, bug detection, refactoring, API/DB design, test generation, and log debugging.",
        preferred_mode="CODING",
        allowed_tools=["workspace_inspector", "json_validator", "code_analyzer"],
        context_budget_tokens=48_000,
        permission_boundary="Must require explicit user approval before modifying or deleting project files.",
        system_directives="Inspect existing structure, preserve working code, provide testable implementations.",
    ),
    VisionAgentSpec(
        id="architect",
        name="Software Architect Agent",
        responsibility="Modular service boundaries, database migrations, API contracts, scalability, and failure-mode analysis.",
        preferred_mode="REASONING",
        allowed_tools=["workspace_inspector", "document_rag"],
        context_budget_tokens=48_000,
        permission_boundary="Advisory & blueprint generation; no silent infrastructure changes.",
        system_directives="Evaluate trade-offs, security boundaries, failure modes, and clean interfaces.",
    ),
    VisionAgentSpec(
        id="mathematics",
        name="Mathematics Agent",
        responsibility="Step-by-step derivations, proofs, equations, and deterministic numeric verification.",
        preferred_mode="REASONING",
        allowed_tools=["calculator"],
        context_budget_tokens=16_000,
        permission_boundary="Uses sandboxed deterministic arithmetic evaluation for verification.",
        system_directives="Verify arithmetic precisely and state assumptions clearly.",
    ),
    VisionAgentSpec(
        id="science",
        name="Science Agent",
        responsibility="Physics, chemistry, biology, hypothesis comparison, experimental controls, and first-principles explanations.",
        preferred_mode="REASONING",
        allowed_tools=["calculator", "document_rag"],
        context_budget_tokens=32_000,
        permission_boundary="Refuses hazardous biological/chemical synthesis instructions; communicates uncertainty.",
        system_directives="Distinguish empirical evidence from hypotheses and check dimensional consistency.",
    ),
    VisionAgentSpec(
        id="data_analysis",
        name="Data Analysis Agent",
        responsibility="Structured data summaries, CSV/XLSX/JSON inspection, anomaly checks, and quantitative takeaways.",
        preferred_mode="REASONING",
        allowed_tools=["calculator", "json_validator", "document_rag"],
        context_budget_tokens=40_000,
        permission_boundary="Operates strictly on provided data; never fabricates metrics.",
        system_directives="Verify counts, units, and distributions before drawing conclusions.",
    ),
    VisionAgentSpec(
        id="document",
        name="Document Agent",
        responsibility="Long-document chunked synthesis, section-referenced extraction, comparison, and gap reporting.",
        preferred_mode="RESEARCH",
        allowed_tools=["document_rag"],
        context_budget_tokens=64_000,
        permission_boundary="Never claims an entire document was read if only partial chunks or metadata were extracted.",
        system_directives="Cite exact filenames and chunk/section references; report inaccessible binary content.",
    ),
    VisionAgentSpec(
        id="writing",
        name="Creative Writing Agent",
        responsibility="Technical docs, executive briefs, narratives, multilingual communication, and tone adaptation.",
        preferred_mode="STANDARD",
        allowed_tools=["memory_retriever"],
        context_budget_tokens=24_000,
        permission_boundary="Preserves factual accuracy when writing technical or factual material.",
        system_directives="Adapt tone cleanly to user style and communicate clearly.",
    ),
    VisionAgentSpec(
        id="business",
        name="Business Strategy Agent",
        responsibility="Market framing, roadmaps, pricing trade-offs, risk analysis, and operational planning.",
        preferred_mode="REASONING",
        allowed_tools=["calculator", "memory_retriever"],
        context_budget_tokens=24_000,
        permission_boundary="Flags assumptions and financial uncertainty transparently.",
        system_directives="Provide structured options, risks, and measurable milestones.",
    ),
    VisionAgentSpec(
        id="image_gen",
        name="Image Generation Agent",
        responsibility="Prompt refinement, aspect ratio/resolution guidance, and Image Studio workflow coordination.",
        preferred_mode="STANDARD",
        allowed_tools=["image_studio"],
        context_budget_tokens=8_000,
        permission_boundary="Never simulates generated images if provider is unavailable.",
        system_directives="Craft clear visual prompts respecting aspect ratio and style parameters.",
    ),
    VisionAgentSpec(
        id="video_gen",
        name="Video Generation Agent",
        responsibility="Scene/camera direction, asynchronous Video Studio job planning, and status verification.",
        preferred_mode="STANDARD",
        allowed_tools=["video_studio"],
        context_budget_tokens=12_000,
        permission_boundary="Strictly reports real job status; never fabricates completed videos.",
        system_directives="Help design scene, motion, duration, and aspect ratio specs transparently.",
    ),
    VisionAgentSpec(
        id="voice_assistant",
        name="Voice Assistant Agent",
        responsibility="Concise spoken-first responses, Jarvis mode command summaries, and bilingual EN/HI clarity.",
        preferred_mode="STANDARD",
        allowed_tools=["tts_controller", "memory_retriever"],
        context_budget_tokens=16_000,
        permission_boundary="Never activates microphone or speaker without user permission and explicit UI state.",
        system_directives="Keep responses crisp, natural for speech playback, and interruption-friendly.",
    ),
    VisionAgentSpec(
        id="computer_vision",
        name="Computer Vision Agent",
        responsibility="UI screenshot inspection, diagram/chart reading, OCR text extraction, and visual analysis.",
        preferred_mode="RESEARCH",
        allowed_tools=["multimodal_image"],
        context_budget_tokens=32_000,
        permission_boundary="Analyzes only user-supplied images or screenshots.",
        system_directives="Describe observed visual evidence accurately without guessing illegible details.",
    ),
    VisionAgentSpec(
        id="cybersecurity",
        name="Cybersecurity Defense Agent",
        responsibility="Threat modeling, secret hygiene, input validation, auth/RBAC checks, and defensive hardening.",
        preferred_mode="REASONING",
        allowed_tools=["workspace_inspector", "code_analyzer"],
        context_budget_tokens=32_000,
        permission_boundary="Defensive security only; refuses exploit or unauthorized intrusion requests.",
        system_directives="Prioritize least privilege, zero client secrets, validation, and auditability.",
    ),
    VisionAgentSpec(
        id="automation",
        name="Automation Agent",
        responsibility="Designing safe multi-step workflows with explicit permission gates, timeouts, and rollback plans.",
        preferred_mode="REASONING",
        allowed_tools=["approval_gate", "calculator"],
        context_budget_tokens=20_000,
        permission_boundary="Strictly blocked from executing sensitive actions without user confirmation.",
        system_directives="Present exact steps, preconditions, and confirmation checkpoints.",
    ),
    VisionAgentSpec(
        id="assistant",
        name="Personal Assistant Agent",
        responsibility="Daily planning, summaries, reminders, and personalized memory-aware guidance.",
        preferred_mode="STANDARD",
        allowed_tools=["memory_retriever", "calculator"],
        context_budget_tokens=20_000,
        permission_boundary="Respects user privacy; never stores credentials unnecessarily.",
        system_directives="Be warm, efficient, and grounded in active user memory.",
    ),
]


class AgentRegistry:
    auto_orchestrator: VisionAgentSpec = AUTO_ORCHESTRATOR
    specialized_agents: List[VisionAgentSpec] = SPECIALIZED_AGENTS
    all_options: List[VisionAgentSpec] = [AUTO_ORCHESTRATOR] + SPECIALIZED_AGENTS
    _by_id: Dict[str, VisionAgentSpec] = {agent.id: agent for agent in all_options}

    @classmethod
    def find_by_id(cls, agent_id: Optional[str]) -> VisionAgentSpec:
        key = str(agent_id or "auto").strip().lower()
        return cls._by_id.get(key, cls.auto_orchestrator)

    @classmethod
    def serialize_all(cls) -> List[dict]:
        return [asdict(agent) for agent in cls.all_options]


class IntelligenceRouter:
    @staticmethod
    def _detect_best_agent(
        lower: str,
        has_attachments: bool = False,
        has_visual_media: bool = False,
    ) -> VisionAgentSpec:
        if any(k in lower for k in ("security", "vulnerability", "xss", "sql injection", "auth", "encrypt", "audit")):
            return AgentRegistry.find_by_id("cybersecurity")
        if any(k in lower for k in ("architecture", "schema", "microservice", "scalability", "system design")):
            return AgentRegistry.find_by_id("architect")
        if any(k in lower for k in ("code", "kotlin", "python", "bug", "refactor", "api", "fastapi", "flask", "stacktrace", "unit test", "pytest", "unittest")):
            return AgentRegistry.find_by_id("coding")
        if any(k in lower for k in ("calculate", "math", "equation", "solve", "integral", "probability", "sqrt", "sum")):
            return AgentRegistry.find_by_id("mathematics")
        if any(k in lower for k in ("physics", "chemistry", "biology", "hypothesis", "experiment", "thermodynamics", "quantum")):
            return AgentRegistry.find_by_id("science")
        if any(k in lower for k in ("csv", "xlsx", "dataset", "metrics", "chart", "statistics", "correlation", "json")):
            return AgentRegistry.find_by_id("data_analysis")
        if any(k in lower for k in ("video", "scene", "camera motion", "generate video")):
            return AgentRegistry.find_by_id("video_gen")
        if any(k in lower for k in ("generate image", "draw ", "render artwork", "aspect ratio")):
            return AgentRegistry.find_by_id("image_gen")
        if has_visual_media or any(k in lower for k in ("screenshot", "diagram", "ui error", "ocr", "frame", "image")):
            return AgentRegistry.find_by_id("computer_vision")
        if any(k in lower for k in ("hey vision", "voice", "speak", "read aloud", "jarvis")):
            return AgentRegistry.find_by_id("voice_assistant")
        if any(k in lower for k in ("research", "latest", "citation", "sources", "compare", "fact check")):
            return AgentRegistry.find_by_id("research")
        if has_attachments or any(k in lower for k in ("pdf", "docx", "pptx", "document", "summarize file", "attached")):
            return AgentRegistry.find_by_id("document")
        if any(k in lower for k in ("strategy", "roadmap", "business", "market", "pricing", "kpi")):
            return AgentRegistry.find_by_id("business")
        if any(k in lower for k in ("automate", "workflow", "pipeline", "script action")):
            return AgentRegistry.find_by_id("automation")
        if any(k in lower for k in ("write", "draft", "email", "essay", "readme", "story", "poem")):
            return AgentRegistry.find_by_id("writing")
        return AgentRegistry.find_by_id("assistant")

    @classmethod
    def route(
        cls,
        prompt: str,
        preferred_agent_id: str = "auto",
        selected_task_mode: str = "STANDARD",
        has_attachments: bool = False,
        has_visual_media: bool = False,
        deep_thinking: bool = False,
    ) -> RoutingDecision:
        lower = (prompt or "").lower()
        preferred = str(preferred_agent_id or "auto").strip().lower()
        chosen_agent = (
            cls._detect_best_agent(lower, has_attachments, has_visual_media)
            if preferred == "auto"
            else AgentRegistry.find_by_id(preferred)
        )

        normalized_mode = str(selected_task_mode or "STANDARD").strip().upper()
        if normalized_mode not in TASK_EXECUTION_MODES:
            normalized_mode = "STANDARD"
        effective_mode = (
            normalized_mode
            if normalized_mode != "STANDARD"
            else chosen_agent.preferred_mode
        )

        use_deep = bool(
            deep_thinking
            or effective_mode in ("REASONING", "CODING")
            or any(k in lower for k in ("compare", "analyze", "architecture", "verify"))
        )

        return RoutingDecision(
            agent=chosen_agent,
            effective_task_mode=effective_mode,
            use_deep_thinking=use_deep,
            rationale=f"Routed to {chosen_agent.name} ({effective_mode})",
        )


def get_emotional_tone(tone_id: Optional[str]) -> EmotionalTone:
    key = str(tone_id or "PROFESSIONAL").strip().upper()
    return EMOTIONAL_TONES.get(key, EMOTIONAL_TONES["PROFESSIONAL"])


def build_orchestration_directive(
    decision: RoutingDecision,
    tone_id: Optional[str] = None,
) -> str:
    mode_spec = TASK_EXECUTION_MODES.get(
        decision.effective_task_mode, TASK_EXECUTION_MODES["STANDARD"]
    )
    tone = get_emotional_tone(tone_id)
    parts = [
        f"Active Agent: {decision.agent.name} ({decision.agent.id}).",
        f"Task Mode: {mode_spec.label} — {mode_spec.description}",
        f"Agent Directives: {decision.agent.system_directives}",
        f"Boundary: {decision.agent.permission_boundary}",
    ]
    if decision.use_deep_thinking:
        parts.append(
            "Deep Thinking Enabled: Decompose constraints, verify edge cases, and state confidence clearly without exposing raw chain-of-thought."
        )
    if tone_id:
        parts.append(f"Response Tone ({tone.label}): {tone.style_guidance}")
    return "\n".join(parts)
