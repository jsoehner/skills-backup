#!/usr/bin/env python3
"""
setup_scan_scope.py - Proactively detect and configure security-scan scope
exclusions (.scanignore, .semgrepignore, .gitignore artifact block, and
piolium/KNOWLEDGE-BASE.md) for any repository.

Stdlib-only, symlink-safe, and idempotent.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import sys
from pathlib import Path

DEFAULT_ARTIFACT_DIRS = [
    "security-scan/",
    "security-remediation/",
    "piolium/",
    ".vvaharness/",
]

SUPPORTING_SCRIPT_PATTERNS = [
    "*cbom*",
    "*sbom*",
    "*crypto_ast*",
    "*trivy*",
    "*semgrep*",
    "*gitleaks*",
    "*sarif*",
    "*guardrail*",
    "*gatekeeper*",
    "*adr_*",
    "*adr-*",
    "*pqc*",
    "*scan_crypto*",
    "*security_posture*",
    "*dependency_check*",
    "*vvah*",
    "*piolium*",
]

MANAGED_START = "# >>> security-scan-scope-hygiene (managed) >>>"
MANAGED_END = "# <<< security-scan-scope-hygiene (managed) <<<"


def is_safe_subpath(root: Path, candidate: Path) -> bool:
    try:
        resolved_root = root.resolve(strict=True)
        resolved_candidate = candidate.resolve(strict=False)
        return os.path.commonpath([str(resolved_root), str(resolved_candidate)]) == str(resolved_root)
    except (OSError, ValueError):
        return False


def detect_exclusions(repo: Path, extra: list[str]) -> tuple[list[str], list[str]]:
    """Return (detected_dirs, detected_files) relative POSIX paths."""
    dirs: list[str] = []
    files: list[str] = []

    # Always include standard generated scan output dirs
    for d in DEFAULT_ARTIFACT_DIRS:
        dirs.append(d)

    # Custom GitHub Actions & GitHub helper scripts
    for rel in [".github/actions", ".github/scripts", "scripts/ci", "scripts/security", "tools/ci"]:
        target = repo / rel
        if target.exists() and target.is_dir() and not target.is_symlink() and is_safe_subpath(repo, target):
            dirs.append(rel.rstrip("/") + "/")

    # Mixed scripts/ directory: selectively identify CI/security-scanning helpers
    scripts_dir = repo / "scripts"
    if scripts_dir.exists() and scripts_dir.is_dir() and not scripts_dir.is_symlink():
        for child in sorted(scripts_dir.iterdir()):
            if child.is_symlink() or not is_safe_subpath(repo, child):
                continue
            name_lower = child.name.lower()
            if child.is_file() and any(fnmatch.fnmatch(name_lower, pat) for pat in SUPPORTING_SCRIPT_PATTERNS):
                files.append(f"scripts/{child.name}")

    # User-supplied extra exclusions
    for item in extra:
        cleaned = item.strip().replace("\\", "/")
        if not cleaned or cleaned.startswith("/") or ".." in cleaned.split("/"):
            continue
        if cleaned.endswith("/"):
            dirs.append(cleaned)
        else:
            files.append(cleaned)

    # Deduplicate preserving order
    dirs = list(dict.fromkeys(dirs))
    files = list(dict.fromkeys(files))
    return dirs, files


def merge_managed_block(existing: str, block_lines: list[str]) -> str:
    block = "\n".join([MANAGED_START, *block_lines, MANAGED_END])
    if MANAGED_START in existing and MANAGED_END in existing:
        before = existing.split(MANAGED_START, 1)[0].rstrip("\n")
        after = existing.split(MANAGED_END, 1)[1].lstrip("\n")
        parts = [p for p in [before, block, after] if p]
        return "\n\n".join(parts) + "\n"
    if existing.strip():
        return existing.rstrip("\n") + "\n\n" + block + "\n"
    return block + "\n"


def build_piolium_kb(dirs: list[str], files: list[str]) -> str:
    lines = [
        "# Repository Security Scope & Non-Runtime Tooling",
        "",
        "The following paths contain offline CI/CD workflows, custom GitHub Actions,",
        "SBOM/CBOM/SAST helper scripts, or generated scan outputs. They are **not** part",
        "of the deployed application runtime attack surface and should be excluded from",
        "application vulnerability findings:",
        "",
        "## Excluded Directories",
    ]
    for d in dirs:
        lines.append(f"- `{d}`")
    lines.append("")
    lines.append("## Excluded Supporting Scripts")
    if files:
        for f in files:
            lines.append(f"- `{f}`")
    else:
        lines.append("- *(none detected in mixed `scripts/`)*")
    lines.extend(
        [
            "",
            "## Note",
            "- Secret scanning (Gitleaks) and workflow linters remain responsible for",
            "  `.github/workflows/`, `.github/actions/`, and CI helper scripts.",
            "",
        ]
    )
    return "\n".join(lines)


def write_or_preview(path: Path, content: str, apply: bool) -> None:
    action = "WRITE" if apply else "DRY-RUN"
    print(f"[{action}] {path}")
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Setup canonical .scanignore and scanner scope exclusions.")
    parser.add_argument("--repo", required=True, help="Target repository directory")
    parser.add_argument("--extra-exclude", action="append", default=[], help="Additional relative path/glob to exclude")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview changes without writing files (default)")
    mode.add_argument("--apply", action="store_true", help="Write exclusion files to the repository")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"ERROR: repository path does not exist: {repo}", file=sys.stderr)
        return 2

    apply = bool(args.apply)
    dirs, files = detect_exclusions(repo, args.extra_exclude)
    all_entries = [*dirs, *files]

    print(f"Repository: {repo}")
    print(f"Detected excluded directories ({len(dirs)}): {', '.join(dirs)}")
    print(f"Detected excluded files ({len(files)}): {', '.join(files) if files else '(none)'}")
    print()

    # 1. .scanignore
    scanignore_path = repo / ".scanignore"
    existing_scanignore = scanignore_path.read_text(encoding="utf-8") if scanignore_path.exists() else ""
    write_or_preview(scanignore_path, merge_managed_block(existing_scanignore, all_entries), apply)

    # 2. .semgrepignore
    semgrepignore_path = repo / ".semgrepignore"
    existing_semgrep = semgrepignore_path.read_text(encoding="utf-8") if semgrepignore_path.exists() else ""
    write_or_preview(semgrepignore_path, merge_managed_block(existing_semgrep, all_entries), apply)

    # 3. .gitignore (generated scan outputs only)
    gitignore_path = repo / ".gitignore"
    existing_gitignore = gitignore_path.read_text(encoding="utf-8") if gitignore_path.exists() else ""
    write_or_preview(gitignore_path, merge_managed_block(existing_gitignore, DEFAULT_ARTIFACT_DIRS), apply)

    # 4. piolium/KNOWLEDGE-BASE.md
    kb_path = repo / "piolium" / "KNOWLEDGE-BASE.md"
    write_or_preview(kb_path, build_piolium_kb(dirs, files), apply)

    # Print optional snippets for VVAH & CodeQL
    print("\n--- Optional VVAH config.local.yaml snippet ---")
    print("step1:")
    print("  exclude_dirs:")
    for d in dirs:
        print(f"    - {d.rstrip('/')}")
    if files:
        print("  exclude_globs:")
        for f in files:
            print(f"    - \"**/{f}\"")

    print("\n--- Optional CodeQL .github/codeql/codeql-config.yml snippet ---")
    print("paths-ignore:")
    for entry in all_entries:
        print(f"  - \"{entry.rstrip('/')}/**\"" if entry.endswith("/") else f"  - \"{entry}\"")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
