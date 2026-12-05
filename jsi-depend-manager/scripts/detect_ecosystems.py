#!/usr/bin/env python3
"""Detect Dependabot ecosystems, fork status, and CI readiness for GitHub repos or local paths.

Supports 18+ Dependabot v2 ecosystems across all major programming languages and
infrastructure stacks. Enforces the Forked Repository Guardrail by checking
upstream activity before recommending automated Dependabot modifications.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# Ordered ecosystem detection rules: (ecosystem_name, group_key, filename_patterns, supports_cooldown)
ECOSYSTEM_RULES: list[tuple[str, str, list[str], bool]] = [
    ("github-actions", "gha-minor-and-patch", [".github/workflows/*.yml", ".github/workflows/*.yaml", "action.yml", "action.yaml", ".github/actions/*/action.yml", ".github/actions/*/action.yaml"], False),
    ("uv", "python-uv-updates", ["uv.lock"], True),
    ("pip", "python-updates", ["requirements.txt", "requirements-*.txt", "requirements/*.txt", "pyproject.toml", "setup.py", "setup.cfg", "Pipfile", "poetry.lock"], True),
    ("bun", "bun-updates", ["bun.lock", "bun.lockb"], True),
    ("npm", "js-ts-updates", ["package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml"], True),
    ("maven", "java-maven-updates", ["pom.xml"], True),
    ("gradle", "java-gradle-updates", ["build.gradle", "build.gradle.kts", "gradle/libs.versions.toml"], True),
    ("gomod", "go-updates", ["go.mod"], True),
    ("cargo", "rust-updates", ["Cargo.toml"], True),
    ("nuget", "dotnet-updates", ["*.csproj", "*.fsproj", "*.vbproj", "Directory.Packages.props", "packages.config"], True),
    ("bundler", "ruby-updates", ["Gemfile", "Gemfile.lock"], True),
    ("composer", "php-updates", ["composer.json"], True),
    ("swift", "swift-updates", ["Package.swift"], True),
    ("pub", "dart-flutter-updates", ["pubspec.yaml"], True),
    ("mix", "elixir-updates", ["mix.exs"], True),
    ("docker", "docker-updates", ["Dockerfile", "Dockerfile.*", "*.Dockerfile"], False),
    ("docker-compose", "docker-compose-updates", ["docker-compose.yml", "docker-compose.yaml", "docker-compose.*.yml", "compose.yml", "compose.yaml"], False),
    ("terraform", "terraform-updates", ["*.tf", ".terraform.lock.hcl"], False),
    ("helm", "helm-updates", ["Chart.yaml"], False),
    ("devcontainers", "devcontainer-updates", [".devcontainer/devcontainer.json"], False),
    ("gitsubmodule", "submodule-updates", [".gitmodules"], False),
]

ABANDONED_THRESHOLD_DAYS = 548  # ~18 months
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "target", "dist", "build", "__pycache__", "vendor"}


def run_gh(args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def match_paths(paths: list[str]) -> dict[str, list[str]]:
    """Return mapping of package-ecosystem -> sorted list of relative directories."""
    detected: dict[str, set[str]] = {}
    norm_paths = [p[2:] if p.startswith("./") else p.lstrip("/") for p in paths]

    for eco, _group, patterns, _cooldown in ECOSYSTEM_RULES:
        for rel_path in norm_paths:
            basename = os.path.basename(rel_path)
            matched = False
            for pat in patterns:
                if "/" in pat:
                    if fnmatch.fnmatch(rel_path, pat):
                        matched = True
                        break
                else:
                    if fnmatch.fnmatch(basename, pat):
                        matched = True
                        break
            if matched:
                if eco in ("github-actions", "devcontainers", "gitsubmodule"):
                    directory = "/"
                else:
                    parent = os.path.dirname(rel_path)
                    directory = "/" if not parent else f"/{parent}"
                detected.setdefault(eco, set()).add(directory)

    # Deduplicate overlapping uv + pip in the exact same directory (prefer uv)
    if "uv" in detected and "pip" in detected:
        detected["pip"] -= detected["uv"]
        if not detected["pip"]:
            del detected["pip"]

    # Deduplicate overlapping bun + npm in the exact same directory (prefer bun)
    if "bun" in detected and "npm" in detected:
        detected["npm"] -= detected["bun"]
        if not detected["npm"]:
            del detected["npm"]

    return {k: sorted(v) for k, v in detected.items()}


def inspect_local(path: str) -> dict[str, Any]:
    root = Path(path).resolve()
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            rel = os.path.relpath(os.path.join(dirpath, fname), root).replace(os.sep, "/")
            files.append(rel)

    ecosystems = match_paths(files)
    has_ci = "github-actions" in ecosystems
    has_dependabot = any(f in (".github/dependabot.yml", ".github/dependabot.yaml") for f in files)
    return {
        "target": str(root),
        "mode": "local",
        "fork_status": "LOCAL_UNCHECKED",
        "eligible": True,
        "has_ci": has_ci,
        "has_dependabot_yml": has_dependabot,
        "ecosystems": ecosystems,
    }


def inspect_remote(repo: str) -> dict[str, Any]:
    rc, out, err = run_gh(["api", f"repos/{repo}"])
    if rc != 0:
        return {"target": repo, "mode": "remote", "error": err or "gh api repos failed", "eligible": False}

    meta = json.loads(out)
    is_fork = bool(meta.get("fork"))
    is_archived = bool(meta.get("archived"))
    default_branch = meta.get("default_branch") or "main"

    fork_status = "STANDALONE"
    eligible = not is_archived
    if is_archived:
        fork_status = "ARCHIVED"
    elif is_fork:
        parent = meta.get("parent") or {}
        parent_slug = parent.get("full_name", "").strip("/")
        fork_status = "FORK_ACTIVE"
        eligible = False
        if parent_slug:
            p_rc, p_out, _ = run_gh(["api", f"repos/{parent_slug}", "--jq", "{archived: .archived, pushed_at: .pushed_at}"])
            if p_rc != 0:
                fork_status = "FORK_UPSTREAM_DELETED"
                eligible = True
            else:
                p_meta = json.loads(p_out)
                if p_meta.get("archived"):
                    fork_status = "FORK_UPSTREAM_ARCHIVED"
                    eligible = True
                elif p_meta.get("pushed_at"):
                    pushed = datetime.fromisoformat(p_meta["pushed_at"].replace("Z", "+00:00"))
                    if datetime.now(timezone.utc) - pushed > timedelta(days=ABANDONED_THRESHOLD_DAYS):
                        fork_status = "FORK_UPSTREAM_ABANDONED"
                        eligible = True

    t_rc, t_out, t_err = run_gh([
        "api", f"repos/{repo}/git/trees/{default_branch}?recursive=1",
        "--jq", '[.tree[] | select(.type == "blob") | .path]',
    ])
    if t_rc != 0:
        return {
            "target": repo,
            "mode": "remote",
            "fork_status": fork_status,
            "eligible": False,
            "error": t_err or "Failed to list repository tree",
        }

    files = json.loads(t_out)
    ecosystems = match_paths(files)
    has_ci = "github-actions" in ecosystems
    has_dependabot = any(f in (".github/dependabot.yml", ".github/dependabot.yaml") for f in files)

    return {
        "target": repo,
        "mode": "remote",
        "default_branch": default_branch,
        "fork_status": fork_status,
        "eligible": eligible,
        "auto_merge_allowed": bool(meta.get("allow_auto_merge")),
        "has_ci": has_ci,
        "has_dependabot_yml": has_dependabot,
        "ecosystems": ecosystems,
    }


def render_dependabot_yaml(ecosystems: dict[str, list[str]]) -> str:
    """Render a standardized multi-ecosystem .github/dependabot.yml from detected ecosystems."""
    rule_map = {eco: (group, cooldown) for eco, group, _pats, cooldown in ECOSYSTEM_RULES}
    has_cooldown_eco = any(rule_map.get(eco, ("", False))[1] for eco in ecosystems)
    lines = ["version: 2", ""]
    if has_cooldown_eco:
        lines.extend([
            "multi-ecosystem-groups:",
            "  all-minor-and-patch:",
            "    schedule:",
            '      interval: "weekly"',
            '      day: "monday"',
            '      time: "06:00"',
            '      timezone: "UTC"',
            "",
        ])
    lines.append("updates:")

    # Always include github-actions first if present (or as baseline)
    ordered_ecos = sorted(ecosystems.keys(), key=lambda x: (x != "github-actions", x))
    for eco in ordered_ecos:
        dirs = ecosystems[eco]
        group_key, supports_cooldown = rule_map.get(eco, (f"{eco}-updates", False))
        lines.append(f'  - package-ecosystem: "{eco}"')
        if len(dirs) == 1:
            lines.append(f'    directory: "{dirs[0]}"')
        else:
            lines.append("    directories:")
            for d in dirs:
                lines.append(f'      - "{d}"')

        if eco == "github-actions":
            lines.extend([
                "    schedule:",
                '      interval: "daily"',
                "    open-pull-requests-limit: 10",
            ])
        elif supports_cooldown:
            lines.extend([
                '    multi-ecosystem-group: "all-minor-and-patch"',
                "    open-pull-requests-limit: 10",
                "    cooldown:",
                "      default-days: 4",
            ])
        else:
            lines.extend([
                "    schedule:",
                '      interval: "weekly"',
                "    open-pull-requests-limit: 5",
            ])

        lines.extend([
            "    groups:",
            f"      {group_key}:",
            '        patterns: ["*"]',
            '        update-types: ["minor", "patch"]',
            "",
        ])

    return "\n".join(lines).rstrip() + "\n"


def render_table(results: list[dict[str, Any]]) -> str:
    header = [
        "| Repository | Fork Status | Eligible | CI Present | Dependabot Config | Detected Ecosystems |",
        "| :--- | :--- | :---: | :---: | :---: | :--- |",
    ]
    rows = []
    for r in results:
        if "error" in r:
            rows.append(f"| `{r['target']}` | ERROR | No | - | - | {r['error']} |")
            continue
        ecos = ", ".join(sorted(r["ecosystems"].keys())) or "None"
        rows.append(
            f"| `{r['target']}` | {r['fork_status']} | {'Yes' if r['eligible'] else 'No'} "
            f"| {'Yes' if r['has_ci'] else 'No (NO_CI)'} | {'Yes' if r['has_dependabot_yml'] else 'Missing'} | {ecos} |"
        )
    return "\n".join(header + rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect Dependabot ecosystems and repo readiness.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--repo", help="GitHub repository slug (org/repo)")
    group.add_argument("--repos-file", help="Path to file containing one org/repo per line")
    group.add_argument("--local", help="Local directory path to scan")
    parser.add_argument("--format", choices=["json", "table", "yaml"], default="json")
    parser.add_argument("--delay", type=float, default=0.0, help="Seconds to pause between remote repo calls")
    args = parser.parse_args()

    results: list[dict[str, Any]] = []
    if args.local:
        results.append(inspect_local(args.local))
    elif args.repo:
        results.append(inspect_remote(args.repo))
    elif args.repos_file:
        with open(args.repos_file, "r", encoding="utf-8") as fh:
            repos = [line.strip() for line in fh if line.strip() and not line.strip().startswith("#")]
        for idx, repo in enumerate(repos):
            results.append(inspect_remote(repo))
            if args.delay > 0 and idx < len(repos) - 1:
                time.sleep(args.delay)

    if args.format == "json":
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    elif args.format == "table":
        print(render_table(results))
    elif args.format == "yaml":
        target = results[0]
        if "error" in target:
            print(f"Error: {target['error']}", file=sys.stderr)
            return 1
        if not target.get("eligible", True):
            print(f"Refusing to generate config for ineligible repo ({target.get('fork_status')}).", file=sys.stderr)
            return 2
        print(render_dependabot_yaml(target["ecosystems"]))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
