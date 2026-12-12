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
import re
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
DEFAULT_COOLDOWN_DAYS = 7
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


SEVERITY_ORDER = ("critical", "high", "medium", "low")
SEMVER_TITLE_RE = re.compile(
    r"from\s+v?(\d+)\.(\d+)(?:\.(\d+))?\s+to\s+v?(\d+)\.(\d+)(?:\.(\d+))?",
    re.IGNORECASE,
)


def classify_semver_from_title(title: str) -> str:
    """Infer semver bump type (major/minor/patch/unknown) from a Dependabot PR title."""
    match = SEMVER_TITLE_RE.search(title)
    if not match:
        return "unknown"
    old_maj, old_min, old_pat, new_maj, new_min, new_pat = (
        int(match.group(1)),
        int(match.group(2)),
        int(match.group(3) or 0),
        int(match.group(4)),
        int(match.group(5)),
        int(match.group(6) or 0),
    )
    if new_maj != old_maj:
        return "major"
    if new_min != old_min:
        return "minor"
    if new_pat != old_pat:
        return "patch"
    return "unknown"


def summarize_ci_checks(checks: list[dict[str, Any]]) -> tuple[str, int, int]:
    """Return (status, passed_count, total_count) for a PR's statusCheckRollup."""
    total = len(checks)
    if total == 0:
        return "NO_CI", 0, 0
    passed = 0
    failed = 0
    pending = 0
    for chk in checks:
        conclusion = (chk.get("conclusion") or chk.get("state") or "").upper()
        status = (chk.get("status") or "").upper()
        if conclusion in ("SUCCESS", "SKIPPED", "NEUTRAL"):
            passed += 1
        elif conclusion in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED", "ACTION_REQUIRED", "STARTUP_FAILURE"):
            failed += 1
        elif status in ("IN_PROGRESS", "QUEUED", "PENDING", "EXPECTED") or not conclusion:
            pending += 1
        else:
            pending += 1
    if failed > 0:
        return "FAILING", passed, total
    if pending > 0:
        return "PENDING", passed, total
    return "PASSING", passed, total


def lockfile_upgrade_hint(ecosystem: str, package: str, patched: str | None) -> str:
    """Return a concise manual remediation command when no Dependabot PR is open."""
    ver = f"=={patched}" if patched else ""
    eco = ecosystem.lower()
    if eco in ("pip", "python"):
        return f"uv lock --upgrade-package {package}  # or pin {package}>={patched or 'latest'}"
    if eco in ("npm", "javascript"):
        return f"npm audit fix  # or add overrides for {package}>={patched or 'latest'}"
    if eco in ("gomod", "go"):
        return f"go get {package}@v{patched or 'latest'} && go mod tidy"
    if eco in ("cargo", "rust"):
        return f"cargo update -p {package}"
    if eco in ("maven", "gradle"):
        return f"Bump {package} to {patched or 'patched version'} in pom.xml / build.gradle"
    if eco in ("bundler", "rubygems"):
        return f"bundle update --conservative {package}"
    if eco in ("composer", "php"):
        return f"composer update {package}"
    return f"Upgrade {package} ({ver or 'patched release'}) in lockfile"


def fetch_repo_alerts_and_prs(repo: str) -> dict[str, Any]:
    """Fetch open Dependabot security alerts and correlate them with open Dependabot PRs."""
    a_rc, a_out, a_err = run_gh(["api", f"repos/{repo}/dependabot/alerts?state=open&per_page=100"])
    if a_rc != 0:
        return {
            "alerts_available": False,
            "alerts_error": a_err or "UNAVAILABLE (alerts disabled or missing security_events scope)",
            "severity_counts": {s: 0 for s in SEVERITY_ORDER},
            "alerts": [],
            "open_dependabot_prs": [],
        }

    raw_alerts = json.loads(a_out) if a_out else []

    p_rc, p_out, _ = run_gh([
        "pr", "list", "--repo", repo, "--author", "dependabot[bot]", "--state", "open",
        "--json", "number,title,url,mergeable,statusCheckRollup",
    ])
    raw_prs = json.loads(p_out) if (p_rc == 0 and p_out) else []

    enriched_prs: list[dict[str, Any]] = []
    for pr in raw_prs:
        ci_status, passed, total = summarize_ci_checks(pr.get("statusCheckRollup") or [])
        enriched_prs.append({
            "number": pr.get("number"),
            "title": pr.get("title", ""),
            "url": pr.get("url", ""),
            "mergeable": pr.get("mergeable", "UNKNOWN"),
            "semver_bump": classify_semver_from_title(pr.get("title", "")),
            "ci_status": ci_status,
            "ci_passed": passed,
            "ci_total": total,
        })

    severity_counts = {s: 0 for s in SEVERITY_ORDER}
    enriched_alerts: list[dict[str, Any]] = []

    for alert in raw_alerts:
        advisory = alert.get("security_advisory") or {}
        vuln = alert.get("security_vulnerability") or {}
        dep = alert.get("dependency") or {}
        pkg = (dep.get("package") or {}).get("name", "unknown")
        eco = (dep.get("package") or {}).get("ecosystem", "unknown")
        manifest = dep.get("manifest_path", "")
        severity = (advisory.get("severity") or "low").lower()
        if severity not in severity_counts:
            severity = "low"
        severity_counts[severity] += 1

        patched = (vuln.get("first_patched_version") or {}).get("identifier")
        ghsa_id = advisory.get("ghsa_id") or ""
        cve_id = advisory.get("cve_id") or ""

        # Match against open dependabot[bot] PRs by package name (case-insensitive)
        pkg_lower = pkg.lower()
        matched_pr = next(
            (pr for pr in enriched_prs if pkg_lower in pr["title"].lower()),
            None,
        )

        if matched_pr:
            pr_num = matched_pr["number"]
            if matched_pr["ci_status"] == "PASSING" and matched_pr["mergeable"] == "MERGEABLE":
                if severity in ("critical", "high"):
                    if matched_pr["semver_bump"] in ("patch", "minor", "unknown"):
                        action = f"PRIORITY MERGE: gh pr merge {pr_num} --repo {repo} --squash --auto"
                    else:
                        action = f"PRIORITY REVIEW (Major): Review & merge PR #{pr_num} ({matched_pr['url']})"
                elif severity == "medium":
                    action = (
                        f"EASY MANUAL MERGE ({matched_pr['semver_bump']}, {matched_pr['ci_passed']}/{matched_pr['ci_total']} CI green): "
                        f"gh pr merge {pr_num} --repo {repo} --squash --auto"
                    )
                else:
                    action = f"BATCH/MERGE: PR #{pr_num} ({matched_pr['ci_status']})"
            else:
                action = (
                    f"UNBLOCK PR #{pr_num} (CI: {matched_pr['ci_status']}, Mergeable: {matched_pr['mergeable']}): "
                    f"{matched_pr['url']}"
                )
        else:
            action = f"NO PR OPEN: {lockfile_upgrade_hint(eco, pkg, patched)}"

        enriched_alerts.append({
            "number": alert.get("number"),
            "severity": severity,
            "ghsa_id": ghsa_id,
            "cve_id": cve_id,
            "package": pkg,
            "ecosystem": eco,
            "manifest_path": manifest,
            "patched_version": patched,
            "html_url": alert.get("html_url", ""),
            "matched_pr": matched_pr,
            "recommended_action": action,
        })

    # Sort alerts by severity (critical -> high -> medium -> low), then alert number
    sev_rank = {s: idx for idx, s in enumerate(SEVERITY_ORDER)}
    enriched_alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 99), a["number"] or 0))

    return {
        "alerts_available": True,
        "severity_counts": severity_counts,
        "alerts": enriched_alerts,
        "open_dependabot_prs": enriched_prs,
    }


def inspect_remote(repo: str, include_alerts: bool = False) -> dict[str, Any]:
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

    result: dict[str, Any] = {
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
    if include_alerts:
        result.update(fetch_repo_alerts_and_prs(repo))
    return result


def render_dependabot_yaml(
    ecosystems: dict[str, list[str]],
    multi_ecosystem_group: str | None = None,
) -> str:
    """Render a standardized .github/dependabot.yml from detected ecosystems.

    By default, uses per-ecosystem schedule + groups so minor/patch updates batch
    cleanly while major updates stay isolated. When multi_ecosystem_group is
    explicitly requested and 2+ cooldown-enabled ecosystems exist, emits a
    schema-valid multi-ecosystem-groups block with the required sibling
    `patterns: ["*"]` property on each member update entry.
    """
    rule_map = {eco: (group, cooldown) for eco, group, _pats, cooldown in ECOSYSTEM_RULES}
    cooldown_ecos = [eco for eco in ecosystems if rule_map.get(eco, ("", False))[1]]
    use_multi_group = bool(multi_ecosystem_group) and len(cooldown_ecos) >= 2

    lines = ["version: 2", ""]
    if use_multi_group:
        lines.extend([
            "multi-ecosystem-groups:",
            f"  {multi_ecosystem_group}:",
            "    schedule:",
            '      interval: "weekly"',
            '      day: "monday"',
            '      time: "06:00"',
            '      timezone: "UTC"',
            "",
        ])
    lines.append("updates:")

    # Always include github-actions first if present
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
                "    cooldown:",
                f"      default-days: {DEFAULT_COOLDOWN_DAYS}",
                "    groups:",
                f"      {group_key}:",
                '        patterns: ["*"]',
                '        update-types: ["minor", "patch"]',
                "",
            ])
        elif supports_cooldown and use_multi_group:
            lines.extend([
                f'    multi-ecosystem-group: "{multi_ecosystem_group}"',
                '    patterns: ["*"]',
                "    open-pull-requests-limit: 10",
                "    cooldown:",
                f"      default-days: {DEFAULT_COOLDOWN_DAYS}",
                "",
            ])
        elif supports_cooldown:
            lines.extend([
                "    schedule:",
                '      interval: "weekly"',
                '      day: "monday"',
                '      time: "06:00"',
                '      timezone: "UTC"',
                "    open-pull-requests-limit: 10",
                "    cooldown:",
                f"      default-days: {DEFAULT_COOLDOWN_DAYS}",
                "    groups:",
                f"      {group_key}:",
                '        patterns: ["*"]',
                '        update-types: ["minor", "patch"]',
                "",
            ])
        else:
            lines.extend([
                "    schedule:",
                '      interval: "weekly"',
                "    open-pull-requests-limit: 5",
                "    cooldown:",
                f"      default-days: {DEFAULT_COOLDOWN_DAYS}",
                "    groups:",
                f"      {group_key}:",
                '        patterns: ["*"]',
                '        update-types: ["minor", "patch"]',
                "",
            ])

    return "\n".join(lines).rstrip() + "\n"


def render_alerts_report(results: list[dict[str, Any]]) -> str:
    """Render a severity-tiered Dependabot alerts & PR remediation Markdown report."""
    lines = [
        "### Dependabot Security Alert Posture (Severity-Tiered)",
        "",
        "| Repository | Critical | High | Medium | Low | Status / Recommended Action |",
        "| :--- | :---: | :---: | :---: | :---: | :--- |",
    ]
    crit_high_items: list[tuple[str, dict[str, Any]]] = []
    medium_items: list[tuple[str, dict[str, Any]]] = []

    for r in results:
        repo = r["target"]
        if "error" in r:
            lines.append(f"| `{repo}` | - | - | - | - | ERROR: {r['error']} |")
            continue
        if not r.get("alerts_available"):
            lines.append(f"| `{repo}` | - | - | - | - | UNAVAILABLE ({r.get('alerts_error', 'check scope')}) |")
            continue
        counts = r.get("severity_counts") or {}
        c, h, m, lo = counts.get("critical", 0), counts.get("high", 0), counts.get("medium", 0), counts.get("low", 0)
        if c + h > 0:
            status = f"PRIORITY: Resolve {c} critical / {h} high"
        elif m > 0:
            status = f"Easy manual PR review ({m} medium)"
        elif lo > 0:
            status = f"Low-only ({lo}); batch weekly"
        else:
            status = "Clean (0 open alerts)"
        lines.append(f"| `{repo}` | {c} | {h} | {m} | {lo} | {status} |")

        for alert in r.get("alerts") or []:
            if alert["severity"] in ("critical", "high"):
                crit_high_items.append((repo, alert))
            elif alert["severity"] == "medium":
                medium_items.append((repo, alert))

    lines.extend(["", "### Critical & High Priority Remediation Queue", ""])
    if not crit_high_items:
        lines.append("No open Critical or High Dependabot alerts across scanned repositories.")
    else:
        lines.extend([
            "| Repository | Severity | Package | Advisory | Patched | Action |",
            "| :--- | :---: | :--- | :--- | :--- | :--- |",
        ])
        for repo, a in crit_high_items:
            adv = a["cve_id"] or a["ghsa_id"] or f"#{a['number']}"
            lines.append(
                f"| `{repo}` | **{a['severity'].upper()}** | `{a['package']}` ({a['ecosystem']}) "
                f"| {adv} | `{a['patched_version'] or 'N/A'}` | `{a['recommended_action']}` |"
            )

    lines.extend(["", "### Medium Alerts — Easy Manual PR Acceptance", ""])
    if not medium_items:
        lines.append("No open Medium Dependabot alerts across scanned repositories.")
    else:
        lines.extend([
            "| Repository | Package | Advisory | Semver | CI Checks | One-Step Accept |",
            "| :--- | :--- | :--- | :---: | :---: | :--- |",
        ])
        for repo, a in medium_items:
            adv = a["cve_id"] or a["ghsa_id"] or f"#{a['number']}"
            pr = a.get("matched_pr")
            if pr:
                ci_desc = f"{pr['ci_status']} ({pr['ci_passed']}/{pr['ci_total']})"
                accept = f"[PR #{pr['number']}]({pr['url']}) — `gh pr merge {pr['number']} --repo {repo} --squash --auto`"
                semver = pr["semver_bump"]
            else:
                ci_desc = "No PR"
                semver = "-"
                accept = f"`{a['recommended_action']}`"
            lines.append(f"| `{repo}` | `{a['package']}` | {adv} | {semver} | {ci_desc} | {accept} |")

    return "\n".join(lines) + "\n"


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
    parser.add_argument("--format", choices=["json", "table", "yaml", "alerts"], default="json")
    parser.add_argument(
        "--include-alerts",
        action="store_true",
        help="Query open Dependabot security alerts and correlate with open PRs (implied by --format alerts)",
    )
    parser.add_argument(
        "--multi-ecosystem-group",
        default=None,
        help="Opt-in multi-ecosystem group name for --format yaml (emits schema-required patterns: ['*'])",
    )
    parser.add_argument("--delay", type=float, default=0.0, help="Seconds to pause between remote repo calls")
    args = parser.parse_args()

    include_alerts = args.include_alerts or args.format == "alerts"

    results: list[dict[str, Any]] = []
    if args.local:
        results.append(inspect_local(args.local))
    elif args.repo:
        results.append(inspect_remote(args.repo, include_alerts=include_alerts))
    elif args.repos_file:
        with open(args.repos_file, "r", encoding="utf-8") as fh:
            repos = [line.strip() for line in fh if line.strip() and not line.strip().startswith("#")]
        for idx, repo in enumerate(repos):
            results.append(inspect_remote(repo, include_alerts=include_alerts))
            if args.delay > 0 and idx < len(repos) - 1:
                time.sleep(args.delay)

    if args.format == "json":
        print(json.dumps(results if len(results) > 1 else results[0], indent=2))
    elif args.format == "table":
        print(render_table(results))
    elif args.format == "alerts":
        print(render_alerts_report(results))
    elif args.format == "yaml":
        target = results[0]
        if "error" in target:
            print(f"Error: {target['error']}", file=sys.stderr)
            return 1
        if not target.get("eligible", True):
            print(f"Refusing to generate config for ineligible repo ({target.get('fork_status')}).", file=sys.stderr)
            return 2
        print(render_dependabot_yaml(target["ecosystems"], multi_ecosystem_group=args.multi_ecosystem_group))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
