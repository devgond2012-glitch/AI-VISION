import os
import sys
from pathlib import Path

from core.config import BASE_DIR


EXCLUDED_DIRECTORIES = {
    ".git",
    ".cache",
    ".dart_tool",
    ".gradle",
    ".idea",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".secrets",
    ".tox",
    ".venv",
    ".vscode",
    "__pycache__",
    "build",
    "data",
    "dataset",
    "datasets",
    "dist",
    "generated",
    "generated_tools",
    "instance",
    "logs",
    "node_modules",
    "personal_data",
    "private",
    "secrets",
    "target",
    "uploads",
    "user_data",
    "venv",
}
PRIVATE_FILE_NAMES = {
    "chat_history.json",
    "credentials.json",
    "id_ed25519",
    "id_rsa",
    "key.properties",
    "local.properties",
    "memory.json",
    ".npmrc",
    ".pypirc",
    "secrets.json",
    "token.json",
}
PRIVATE_FILE_SUFFIXES = {
    ".csv",
    ".db",
    ".doc",
    ".docx",
    ".jks",
    ".keystore",
    ".key",
    ".log",
    ".mp3",
    ".mp4",
    ".pem",
    ".p12",
    ".pdf",
    ".pfx",
    ".sqlite",
    ".sqlite3",
    ".tmp",
    ".wav",
    ".webm",
    ".xls",
    ".xlsx",
}
MAX_TREE_ENTRIES = 5_000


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


def build_workspace_snapshot(workspace_root):
    root = Path(workspace_root).resolve(strict=True)
    if not root.is_dir():
        raise WorkspaceUnavailableError("Vision workspace ek folder nahi hai.")

    tree_lines = [f"{root.name}/"]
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
            if directory.casefold() not in EXCLUDED_DIRECTORIES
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

            tree_lines.append(f"{'  ' * depth}{filename}")
        if tree_truncated:
            break

    root_name = root.name
    entry_count = len(tree_lines) - 1
    notes = []
    if tree_truncated:
        notes.append(f"Folder tree {MAX_TREE_ENTRIES} entries par limit hua.")
    if unreadable_paths:
        notes.append(f"{len(unreadable_paths)} folder entries read nahi ho sake.")

    reply = (
        f"**{root_name} project structure ready hai.** "
        f"Tree mein {entry_count} entries hain. Source file contents include nahi kiye gaye."
    )
    if notes:
        reply += " " + " ".join(notes)

    return {
        "root_name": root_name,
        "tree": "\n".join(tree_lines),
        "entry_count": entry_count,
        "unreadable_count": len(unreadable_paths),
        "truncated": tree_truncated,
        "reply": reply,
    }
