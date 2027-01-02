"""Move any loose root-level Markdown (.md) files into the MD/ directory."""

from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent.parent
MD_DIR = ROOT / "MD"


def organize_markdown_files() -> list[tuple[Path, Path]]:
    MD_DIR.mkdir(parents=True, exist_ok=True)
    moved: list[tuple[Path, Path]] = []

    for item in sorted(ROOT.iterdir()):
        if not item.is_file() or item.suffix.lower() != ".md":
            continue
        target = MD_DIR / item.name
        if target.exists():
            counter = 2
            while (MD_DIR / f"{item.stem}_{counter}{item.suffix}").exists():
                counter += 1
            target = MD_DIR / f"{item.stem}_{counter}{item.suffix}"
        shutil.move(str(item), str(target))
        moved.append((item, target))

    return moved


if __name__ == "__main__":
    results = organize_markdown_files()
    if not results:
        print("All root Markdown files are already inside MD/.")
    else:
        for src, dst in results:
            print(f"Moved {src.name} -> {dst.relative_to(ROOT)}")
