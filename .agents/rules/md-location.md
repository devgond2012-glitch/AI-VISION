---
trigger: always_on
---

# Markdown Documentation Placement Rule

Always save all project documentation, architecture audits, migration plans, test reports, bug reports, and standalone `.md` files inside the `MD/` folder at the repository root (for example, `MD/ARCHITECTURE.md`, `MD/BUG_REPORT.md`).

- Do **not** create loose `.md` files in the repository root or in `docs/`.
- Exceptions (leave in place):
  - Subproject `README.md` files required by tooling (e.g., `Vision/vision_mobile/README.md`, `Vision/main folder/legacy/README.md`).
  - Antigravity customization files inside `.agents/rules/` or `.agents/skills/*/SKILL.md`.
- Before overwriting an existing file in `MD/`, check whether a file with the same name already exists and choose a clear non-colliding name or put related specs in a subfolder like `MD/docs/`.
