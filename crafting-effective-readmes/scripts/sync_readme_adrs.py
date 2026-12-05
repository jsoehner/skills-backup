#!/usr/bin/env python3
"""Parse a repository's ADR directory and README.md to enforce the Last-4 ADRs rule.

When a repository contains Architecture Decision Records (e.g., docs/adr/*.md),
this script extracts the latest 4 numbered ADRs, builds a concise Architecture
Decisions section with a link to the ADR index README, and updates README.md
in place when --apply is passed.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ADR_DIR_CANDIDATES = ("docs/adr", "docs/adrs", "adr", "doc/adr")
ADR_FILE_RE = re.compile(r"^(?:ADR-)?(\d+)[-_](.+)\.md$", re.IGNORECASE)
ADR_SECTION_RE = re.compile(
    r"(^##\s+(?:[^\n]*\bArchitecture Decision[^\n]*|\bADRs?\b[^\n]*)\n)(.*?)(?=^##\s+|\Z)",
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)


def find_adr_dir(repo_root: Path) -> Path | None:
    for rel in ADR_DIR_CANDIDATES:
        candidate = repo_root / rel
        if candidate.is_dir():
            return candidate
    return None


def extract_adr_meta(adr_file: Path, num_str: str) -> tuple[str, str]:
    """Return (title, one_line_summary) from an ADR markdown file."""
    text = adr_file.read_text(encoding="utf-8", errors="replace")
    title = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("# "):
            title = s[2:].strip()
            break
    if not title:
        slug = adr_file.stem.replace("-", " ").replace("_", " ").title()
        title = f"ADR-{num_str}: {slug}"
    elif not re.match(r"^ADR[- ]?\d+", title, re.IGNORECASE):
        title = f"ADR-{num_str}: {title}"

    # Extract concise summary from Decision or Context paragraph
    summary = ""
    section_match = re.search(
        r"^##\s+(?:Decision|Summary|Context)\b[^\n]*\n+(.*?)(?=^##\s+|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL | re.IGNORECASE,
    )
    if section_match:
        for para in section_match.group(1).split("\n\n"):
            cleaned = re.sub(r"\s+", " ", para.strip())
            cleaned = re.sub(r"^[*-]\s+", "", cleaned)
            cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
            if cleaned and not cleaned.startswith(("#", "|", "```", ">")):
                # Take first sentence, capped at 140 chars
                first_sent = re.split(r"(?<=[.!?])\s+", cleaned)[0]
                summary = first_sent[:137].rstrip() + "..." if len(first_sent) > 140 else first_sent
                break
    return title, summary


def build_adr_section(repo_root: Path, adr_dir: Path, limit: int = 4) -> str | None:
    rel_dir = adr_dir.relative_to(repo_root).as_posix()
    entries: list[tuple[int, str, Path]] = []
    for f in adr_dir.iterdir():
        if not f.is_file() or f.name.lower() == "readme.md":
            continue
        m = ADR_FILE_RE.match(f.name)
        if m:
            entries.append((int(m.group(1)), m.group(1), f))

    if not entries:
        return None

    entries.sort(key=lambda item: item[0], reverse=True)
    latest = entries[:limit]
    has_index = (adr_dir / "README.md").is_file()
    index_rel = f"{rel_dir}/README.md"

    lines = ["## Architecture Decisions (ADRs)", ""]
    for _num, num_str, path in latest:
        title, summary = extract_adr_meta(path, num_str)
        file_rel = f"{rel_dir}/{path.name}"
        if summary:
            lines.append(f"- **[{title}]({file_rel})** — {summary}")
        else:
            lines.append(f"- **[{title}]({file_rel})**")

    lines.append("")
    if has_index:
        lines.append(
            f"Browse the complete decision log ({len(entries)} total ADRs) in [{index_rel}]({index_rel})."
        )
    else:
        lines.append(f"Browse all {len(entries)} ADRs in [`{rel_dir}/`]({rel_dir}/).")

    return "\n".join(lines) + "\n"


def update_readme_text(readme_text: str, new_section: str) -> str:
    if ADR_SECTION_RE.search(readme_text):
        return ADR_SECTION_RE.sub(new_section + "\n", readme_text, count=1).rstrip() + "\n"

    # Insert before Contributing / License / Last reviewed if present
    anchor = re.search(
        r"^(##\s+(?:Contributing|Bundled|License)\b|\*Last reviewed:)",
        readme_text,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    if anchor:
        idx = anchor.start()
        return readme_text[:idx].rstrip() + "\n\n" + new_section + "\n" + readme_text[idx:].lstrip()

    return readme_text.rstrip() + "\n\n" + new_section


def main() -> int:
    parser = argparse.ArgumentParser(description="Enforce Last-4 ADRs progressive disclosure in README.md.")
    parser.add_argument("repo", nargs="?", default=".", help="Path to repository root")
    parser.add_argument("--limit", type=int, default=4, help="Max ADRs to show in README.md (default: 4)")
    parser.add_argument("--apply", action="store_true", help="Write updated README.md in place")
    args = parser.parse_args()

    root = Path(args.repo).resolve()
    adr_dir = find_adr_dir(root)
    if not adr_dir:
        print(f"[INFO] No ADR directory found in {root}; skipping ADR section.")
        return 0

    section = build_adr_section(root, adr_dir, limit=args.limit)
    if not section:
        print(f"[INFO] No numbered ADR files found in {adr_dir}; skipping ADR section.")
        return 0

    readme_path = root / "README.md"
    if not readme_path.is_file():
        print(section)
        return 0

    original = readme_path.read_text(encoding="utf-8")
    updated = update_readme_text(original, section)

    if args.apply:
        if updated != original:
            readme_path.write_text(updated, encoding="utf-8")
            print(f"[OK] Updated {readme_path} with latest {args.limit} ADRs from {adr_dir.relative_to(root)}.")
        else:
            print(f"[OK] {readme_path} already reflects the latest {args.limit} ADRs.")
    else:
        print(section)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
