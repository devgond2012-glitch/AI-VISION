import os
import re
import sys
from pathlib import Path

from core.config import BASE_DIR


EXCLUDED_DIRECTORIES = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "generated",
    "node_modules",
    "target",
    "venv",
}
SOURCE_EXTENSIONS = {
    ".bat",
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".css",
    ".go",
    ".h",
    ".hpp",
    ".html",
    ".ini",
    ".java",
    ".js",
    ".jsx",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".pyi",
    ".rs",
    ".sh",
    ".spec",
    ".sql",
    ".toml",
    ".ts",
    ".tsx",
    ".txt",
    ".vue",
    ".xml",
    ".yaml",
    ".yml",
}
PRIVATE_FILE_NAMES = {
    "chat_history.json",
    "credentials.json",
    "id_ed25519",
    "id_rsa",
    "memory.json",
    "secrets.json",
    "token.json",
}
PRIVATE_FILE_SUFFIXES = {".db", ".key", ".pem", ".pfx", ".p12", ".sqlite"}
MAX_SOURCE_FILES = 150
MAX_SOURCE_FILE_BYTES = 512 * 1024
MAX_TOTAL_SOURCE_BYTES = 2 * 1024 * 1024
MAX_TREE_ENTRIES = 5_000

_SECRET_ASSIGNMENT = re.compile(
    r"(?i)(\b(?:(?:api[_-]?|[a-z0-9]+[_-])?key|access[_-]?token|"
    r"auth[_-]?token|client[_-]?secret|password|passwd|secret|token)"
    r"\b\s*[:=]\s*)(['\"])(.*?)(\2)"
)


class WorkspaceUnavailableError(RuntimeError):
    """Raised when the Vision workspace cannot be resolved safely."""


def resolve_workspace_root():
    configured_root = os.environ.get("VISION_WORKSPACE_DIRECTORY")
    if configured_root:
        root = Path(configured_root).expanduser().resolve()
        if root.is_dir():
            return root
        raise WorkspaceUnavailableError(
            "VISION_WORKSPACE_DIRECTORY folder nahi mil raha. Settings mein sahi "
            "project folder set karein."
        )

    if not getattr(sys, "frozen", False):
        root = Path(BASE_DIR).resolve()
        return root if root.is_dir() else None

    executable = Path(sys.executable).resolve()
    for candidate in list(executable.parents)[:6]:
        if (
            (candidate / "main folder" / "main.py").is_file()
            and (candidate / "templates" / "index.html").is_file()
        ):
            return candidate
    return None


def _is_private_file(path):
    name = path.name.casefold()
    return (
        name.startswith(".env")
        or name in PRIVATE_FILE_NAMES
        or path.suffix.casefold() in PRIVATE_FILE_SUFFIXES
    )


def _is_source_file(path):
    return path.suffix.casefold() in SOURCE_EXTENSIONS and not _is_private_file(path)


def _redact_secrets(source):
    return _SECRET_ASSIGNMENT.sub(
        lambda match: f'{match.group(1)}{match.group(2)}[REDACTED]{match.group(4)}',
        source,
    )


def build_workspace_snapshot(workspace_root):
    root = Path(workspace_root).resolve(strict=True)
    if not root.is_dir():
        raise WorkspaceUnavailableError("Vision workspace ek folder nahi hai.")

    tree_lines = [f"{root.name}/"]
    source_paths = []
    unreadable_paths = []
    tree_truncated = False

    def report_walk_error(error):
        if isinstance(error, OSError) and getattr(error, "filename", None):
            unreadable_paths.append(str(error.filename))

    for current_directory, directories, filenames in os.walk(
        root,
        topdown=True,
        followlinks=False,
        onerror=report_walk_error,
    ):
        current_path = Path(current_directory)
        relative_directory = current_path.relative_to(root)
        depth = len(relative_directory.parts) + 1
        directories[:] = sorted(
            directory
            for directory in directories
            if directory not in EXCLUDED_DIRECTORIES
            and not (current_path / directory).is_symlink()
        )
        filenames.sort()

        for directory in directories:
            if len(tree_lines) >= MAX_TREE_ENTRIES:
                tree_truncated = True
                break
            tree_lines.append(f"{'  ' * depth}{directory}/")
        if tree_truncated:
            break

        for filename in filenames:
            path = current_path / filename
            if path.is_symlink() or _is_private_file(path):
                continue
            if len(tree_lines) >= MAX_TREE_ENTRIES:
                tree_truncated = True
                break

            relative_path = path.relative_to(root)
            tree_lines.append(f"{'  ' * depth}{filename}")
            if _is_source_file(path):
                source_paths.append((relative_path.as_posix(), path))
        if tree_truncated:
            break

    files = []
    included_bytes = 0
    omitted_files = 0
    for source_index, (relative_path, path) in enumerate(source_paths):
        if len(files) >= MAX_SOURCE_FILES:
            omitted_files += len(source_paths) - source_index
            break

        try:
            file_size = path.stat().st_size
            if file_size > MAX_SOURCE_FILE_BYTES:
                omitted_files += 1
                continue
            source = _redact_secrets(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError):
            omitted_files += 1
            unreadable_paths.append(relative_path)
            continue

        source_bytes = len(source.encode("utf-8"))
        if included_bytes + source_bytes > MAX_TOTAL_SOURCE_BYTES:
            omitted_files += len(source_paths) - source_index
            break
        included_bytes += source_bytes
        files.append(
            {
                "path": relative_path,
                "content": source,
                "lines": source.count("\n")
                + int(bool(source) and not source.endswith("\n")),
            }
        )

    root_name = root.name
    source_count = len(source_paths)
    notes = []
    if tree_truncated:
        notes.append(f"Folder tree {MAX_TREE_ENTRIES} entries par limit hua.")
    if omitted_files:
        notes.append(f"{omitted_files} source files size/limit ki wajah se omit hue.")
    if unreadable_paths:
        notes.append(f"{len(unreadable_paths)} files/directories read nahi ho sake.")

    reply = (
        f"**{root_name} project structure ready hai.** "
        f"Tree mein {len(tree_lines) - 1} entries hain; "
        f"{len(files)} source/config files ka code neeche line-by-line diya hai."
    )
    if notes:
        reply += " " + " ".join(notes)

    return {
        "root_name": root_name,
        "tree": "\n".join(tree_lines),
        "files": files,
        "source_file_count": source_count,
        "included_file_count": len(files),
        "omitted_file_count": omitted_files,
        "unreadable_count": len(unreadable_paths),
        "truncated": tree_truncated or bool(omitted_files),
        "reply": reply,
    }
