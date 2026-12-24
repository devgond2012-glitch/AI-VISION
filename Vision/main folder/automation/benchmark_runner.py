import time
from dataclasses import asdict, dataclass
from typing import List

from ai_engine.intelligence_core import IntelligenceRouter
from ai_engine.long_context import chunk_text, retrieve_relevant_chunks
from automation import tool_sandbox


@dataclass(frozen=True)
class BenchmarkCaseResult:
    id: str
    category: str
    name: str
    passed: bool
    latency_ms: int
    detail: str


def _elapsed_ms(start_ns: int) -> int:
    return max(1, (time.perf_counter_ns() - start_ns) // 1_000_000)


def run_local_core_suite() -> dict:
    cases: List[BenchmarkCaseResult] = []

    # 1. Math Reasoning Accuracy
    t1 = time.perf_counter_ns()
    math_res = tool_sandbox.evaluate_math("(2 + 3) * sqrt(144) - 8 / 2")
    math_ok = math_res.success and math_res.output.endswith("= 56")
    cases.append(BenchmarkCaseResult(
        id="math_eval",
        category="Mathematics",
        name="Deterministic Expression Parser",
        passed=math_ok,
        latency_ms=_elapsed_ms(t1),
        detail=math_res.output if math_res.success else math_res.error,
    ))

    # 2. Security Sandbox Rejection
    t2 = time.perf_counter_ns()
    sec_res = tool_sandbox.evaluate_math("exec('rm -rf')")
    sec_ok = not sec_res.success
    cases.append(BenchmarkCaseResult(
        id="sandbox_sec",
        category="Security",
        name="Sandbox Rejects Unsafe Expression",
        passed=sec_ok,
        latency_ms=_elapsed_ms(t2),
        detail="Blocked unsafe expression cleanly" if sec_ok else "Unexpectedly accepted unsafe input",
    ))

    # 3. Coding / JSON Schema Verification
    t3 = time.perf_counter_ns()
    json_res = tool_sandbox.validate_json('{"service":"vision-ai","agents":16,"verified":true}')
    json_ok = json_res.success
    cases.append(BenchmarkCaseResult(
        id="json_schema",
        category="Coding",
        name="Structured JSON Validation",
        passed=json_ok,
        latency_ms=_elapsed_ms(t3),
        detail=json_res.output if json_res.success else json_res.error,
    ))

    # 4. Intelligent Agent Routing
    t4 = time.perf_counter_ns()
    route_sec = IntelligenceRouter.route(
        prompt="Audit this API endpoint for auth and SQL injection vulnerabilities",
        preferred_agent_id="auto",
        selected_task_mode="STANDARD",
        has_attachments=False,
    )
    route_ok = route_sec.agent.id == "cybersecurity" and route_sec.use_deep_thinking
    cases.append(BenchmarkCaseResult(
        id="agent_route",
        category="Orchestration",
        name="Cybersecurity Agent Auto-Routing",
        passed=route_ok,
        latency_ms=_elapsed_ms(t4),
        detail=f"Routed to {route_sec.agent.name} ({route_sec.effective_task_mode})",
    ))

    # 5. Code Snippet Structural Check
    t5 = time.perf_counter_ns()
    code_res = tool_sandbox.analyze_code_snippet('fun greet(): String {\n  return "Vision AI"\n}')
    code_ok = code_res.success and "balanced" in code_res.output
    cases.append(BenchmarkCaseResult(
        id="code_lint",
        category="Coding",
        name="Code Structural Analysis",
        passed=code_ok,
        latency_ms=_elapsed_ms(t5),
        detail=code_res.output if code_res.success else code_res.error,
    ))

    # 6. Long-Context Chunking & RAG Retrieval Accuracy
    t6 = time.perf_counter_ns()
    corpus_lines = []
    for idx in range(8):
        corpus_lines.append(f"Module {idx} handles telemetry serialization and storage persistence.")
        corpus_lines.append("Standard worker throughput remains stable across isolated containers.")
    corpus_lines.append("CRITICAL ANCHOR: Quantum thermal calibration coefficient equals 9.42e-4 in sector B7.")
    for idx in range(8):
        corpus_lines.append(f"Trailing log entry {idx} confirms normal boundary verification.")
    corpus = "\n".join(corpus_lines)

    chunks = chunk_text(
        session_id="bench-conv",
        source_name="calibration.log",
        text=corpus,
        chunk_size_chars=420,
        overlap_chars=80,
    )
    retrieved = retrieve_relevant_chunks(
        query="quantum thermal calibration coefficient",
        chunks=chunks,
        top_k=2,
    )
    rag_ok = (
        len(chunks) >= 2
        and len(retrieved) > 0
        and "9.42e-4" in retrieved[0].chunk.content
        and retrieved[0].chunk.section_ref.startswith("Lines ")
    )
    cases.append(BenchmarkCaseResult(
        id="long_context_rag",
        category="Long Context",
        name="Chunking & Section-Referenced RAG",
        passed=rag_ok,
        latency_ms=_elapsed_ms(t6),
        detail=(
            f"Indexed {len(chunks)} chunks; top match {retrieved[0].chunk.section_ref} "
            f"(score={retrieved[0].score:.2f})"
            if rag_ok
            else f"Failed to index or retrieve target chunk ({len(chunks)} chunks)"
        ),
    ))

    passed = sum(1 for c in cases if c.passed)
    total_latency = sum(c.latency_ms for c in cases)
    accuracy = int((passed * 100) / len(cases)) if cases else 0

    return {
        "total_cases": len(cases),
        "passed_cases": passed,
        "total_latency_ms": total_latency,
        "accuracy_percent": accuracy,
        "cases": [asdict(c) for c in cases],
    }
