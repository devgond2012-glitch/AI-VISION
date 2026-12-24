import json
import math
import time
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SandboxToolResult:
    success: bool
    output: str
    error: str
    duration_ms: int

    def to_dict(self) -> dict:
        return asdict(self)


def _elapsed_ms(start_ns: int) -> int:
    return max(1, (time.perf_counter_ns() - start_ns) // 1_000_000)


class _MathParser:
    """Safe recursive-descent arithmetic parser without eval/exec."""

    def __init__(self, text: str) -> None:
        self.input = text
        self.pos = 0

    def _skip_ws(self) -> None:
        while self.pos < len(self.input) and self.input[self.pos].isspace():
            self.pos += 1

    def _match(self, ch: str) -> bool:
        self._skip_ws()
        if self.pos < len(self.input) and self.input[self.pos] == ch:
            self.pos += 1
            return True
        return False

    def parse_expression(self) -> float:
        value = self._parse_term()
        while True:
            self._skip_ws()
            if self._match("+"):
                value += self._parse_term()
            elif self._match("-"):
                value -= self._parse_term()
            else:
                return value

    def _parse_term(self) -> float:
        value = self._parse_power()
        while True:
            self._skip_ws()
            if self._match("*"):
                value *= self._parse_power()
            elif self._match("/"):
                divisor = self._parse_power()
                if divisor == 0.0:
                    raise ZeroDivisionError("Division by zero.")
                value /= divisor
            else:
                return value

    def _parse_power(self) -> float:
        base = self._parse_factor()
        self._skip_ws()
        if self._match("^"):
            return math.pow(base, self._parse_power())
        return base

    def _parse_factor(self) -> float:
        self._skip_ws()
        if self._match("+"):
            return self._parse_factor()
        if self._match("-"):
            return -self._parse_factor()

        if self._match("("):
            value = self.parse_expression()
            self._skip_ws()
            if not self._match(")"):
                raise ValueError("Missing closing ')'.")
            return value

        if self.pos < len(self.input) and (self.input[self.pos].isdigit() or self.input[self.pos] == "."):
            start = self.pos
            while self.pos < len(self.input) and (self.input[self.pos].isdigit() or self.input[self.pos] == "."):
                self.pos += 1
            token = self.input[start:self.pos]
            try:
                return float(token)
            except ValueError as exc:
                raise ValueError(f"Invalid number token '{token}'.") from exc

        if self.pos < len(self.input) and self.input[self.pos].isalpha():
            start = self.pos
            while self.pos < len(self.input) and (self.input[self.pos].isalnum() or self.input[self.pos] == "_"):
                self.pos += 1
            ident = self.input[start:self.pos].lower()
            self._skip_ws()
            if ident == "pi":
                return math.pi
            if ident == "e":
                return math.e
            if not self._match("("):
                raise ValueError(f"Unknown identifier '{ident}'.")
            arg = self.parse_expression()
            self._skip_ws()
            if not self._match(")"):
                raise ValueError(f"Missing ')' after '{ident}'.")
            if ident == "sqrt":
                if arg < 0:
                    raise ValueError("sqrt of negative number.")
                return math.sqrt(arg)
            if ident == "abs":
                return abs(arg)
            if ident == "sin":
                return math.sin(arg)
            if ident == "cos":
                return math.cos(arg)
            if ident == "ln":
                if arg <= 0:
                    raise ValueError("ln requires positive input.")
                return math.log(arg)
            if ident == "log10":
                if arg <= 0:
                    raise ValueError("log10 requires positive input.")
                return math.log10(arg)
            raise ValueError(f"Unsupported function '{ident}'.")

        raise ValueError(f"Unexpected character at index {self.pos}.")

    def expect_end(self) -> None:
        self._skip_ws()
        if self.pos < len(self.input):
            raise ValueError(f"Unexpected trailing token '{self.input[self.pos:]}'.")


def evaluate_math(expression: str) -> SandboxToolResult:
    start = time.perf_counter_ns()
    cleaned = str(expression or "").strip()
    if not cleaned or len(cleaned) > 200:
        return SandboxToolResult(
            success=False,
            output="",
            error="Expression must be 1–200 characters.",
            duration_ms=_elapsed_ms(start),
        )
    try:
        parser = _MathParser(cleaned)
        value = parser.parse_expression()
        parser.expect_end()
        if math.isnan(value) or math.isinf(value):
            return SandboxToolResult(
                success=False,
                output="",
                error="Result is undefined (NaN/Infinite).",
                duration_ms=_elapsed_ms(start),
            )
        if value % 1.0 == 0.0 and abs(value) < 1e12:
            formatted = str(int(value))
        else:
            formatted = f"{value:.6f}".rstrip("0").rstrip(".")
        return SandboxToolResult(
            success=True,
            output=f"{cleaned} = {formatted}",
            error="",
            duration_ms=_elapsed_ms(start),
        )
    except Exception as exc:
        return SandboxToolResult(
            success=False,
            output="",
            error=str(exc) or "Invalid mathematical expression.",
            duration_ms=_elapsed_ms(start),
        )


def _reject_nonstandard_json_constant(constant: str):
    raise ValueError(f"Non-standard JSON constant '{constant}' is not allowed.")


def validate_json(raw_json: str) -> SandboxToolResult:
    start = time.perf_counter_ns()
    trimmed = str(raw_json or "").strip()
    if not trimmed:
        return SandboxToolResult(
            success=False,
            output="",
            error="JSON input is empty.",
            duration_ms=_elapsed_ms(start),
        )
    if len(trimmed) > 200_000:
        return SandboxToolResult(
            success=False,
            output="",
            error="JSON input exceeds 200,000 characters.",
            duration_ms=_elapsed_ms(start),
        )
    try:
        parsed = json.loads(trimmed, parse_constant=_reject_nonstandard_json_constant)
        if isinstance(parsed, dict):
            summary = f"Valid JSON object ({len(parsed)} top-level keys)"
        elif isinstance(parsed, list):
            summary = f"Valid JSON array ({len(parsed)} items)"
        else:
            summary = f"Valid JSON value ({type(parsed).__name__})"
        return SandboxToolResult(
            success=True,
            output=summary,
            error="",
            duration_ms=_elapsed_ms(start),
        )
    except Exception as exc:
        return SandboxToolResult(
            success=False,
            output="",
            error=f"JSON syntax error: {exc}",
            duration_ms=_elapsed_ms(start),
        )


def analyze_code_snippet(source: str) -> SandboxToolResult:
    start = time.perf_counter_ns()
    text = str(source or "")
    if not text.strip():
        return SandboxToolResult(
            success=False,
            output="",
            error="Source snippet is empty.",
            duration_ms=_elapsed_ms(start),
        )
    lines = text.splitlines()
    non_empty = sum(1 for line in lines if line.strip())
    todo_count = sum(1 for line in lines if "TODO" in line or "FIXME" in line)
    open_braces = text.count("{")
    close_braces = text.count("}")
    if open_braces == close_braces:
        brace_status = f"balanced ({open_braces} pairs)"
    else:
        brace_status = f"UNBALANCED (open={open_braces}, close={close_braces})"
    summary = f"Lines: {len(lines)} total ({non_empty} non-empty) · Braces: {brace_status} · TODOs: {todo_count}"
    return SandboxToolResult(
        success=True,
        output=summary,
        error="",
        duration_ms=_elapsed_ms(start),
    )
