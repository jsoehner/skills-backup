#!/usr/bin/env python3
"""
fleet_dependabot_audit.py - Audit and configure Dependabot across all non-forked
private and public GitHub repositories for the authenticated user.
"""

import argparse
import base64
import json
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple


def run_gh(args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    """Execute a gh CLI command."""
    return subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        check=check,
    )


def get_authenticated_user() -> str:
    proc = run_gh(["api", "user", "--jq", ".login"])
    return proc.stdout.strip()


def list_source_repos(limit: int = 200) -> List[Dict[str, Any]]:
    """List all non-forked, non-archived private and public repos for the user."""
    proc = run_gh([
        "repo", "list",
        "--source",
        "--no-archived",
        "--limit", str(limit),
        "--json", "nameWithOwner,isPrivate,isFork,isArchived,defaultBranchRef",
    ])
    repos = json.loads(proc.stdout)
    return [r for r in repos if not r.get("isFork") and not r.get("isArchived")]


def check_endpoint_204(endpoint: str) -> bool:
    """Return True if a GitHub REST endpoint returns HTTP 204/200."""
    proc = run_gh(["api", "-X", "GET", endpoint], check=False)
    return proc.returncode == 0


def check_automated_security_fixes(repo: str) -> bool:
    proc = run_gh(["api", f"repos/{repo}/automated-security-fixes", "--jq", ".enabled"], check=False)
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def has_workflows(repo: str) -> bool:
    proc = run_gh(["api", f"repos/{repo}/contents/.github/workflows"], check=False)
    return proc.returncode == 0


def get_dependabot_yml(repo: str) -> Tuple[Optional[str], Optional[str]]:
    """Return (decoded_content, sha) of .github/dependabot.yml, or (None, None)."""
    proc = run_gh(["api", f"repos/{repo}/contents/.github/dependabot.yml"], check=False)
    if proc.returncode != 0:
        return None, None
    data = json.loads(proc.stdout)
    content = base64.b64decode(data["content"]).decode("utf-8")
    return content, data["sha"]


def analyze_dependabot_yml(content: Optional[str]) -> Dict[str, Any]:
    """Inspect .github/dependabot.yml for github-actions daily schedule & PR limit."""
    if content is None:
        return {"present": False, "has_actions": False, "interval": None, "pr_limit": None, "compliant": False}

    try:
        import yaml
        doc = yaml.safe_load(content) or {}
    except ImportError:
        has_actions = "github-actions" in content
        return {
            "present": True,
            "has_actions": has_actions,
            "interval": "daily" if "interval: daily" in content else "other",
            "pr_limit": None,
            "compliant": has_actions and "interval: daily" in content,
        }

    updates = doc.get("updates", [])
    for entry in updates:
        if entry.get("package-ecosystem") == "github-actions":
            interval = (entry.get("schedule") or {}).get("interval")
            pr_limit = entry.get("open-pull-requests-limit", 5)
            compliant = interval == "daily" and int(pr_limit) >= 5
            return {
                "present": True,
                "has_actions": True,
                "interval": interval,
                "pr_limit": pr_limit,
                "compliant": compliant,
            }

    return {"present": True, "has_actions": False, "interval": None, "pr_limit": None, "compliant": False}


def build_updated_dependabot_yml(content: Optional[str], owner: str) -> str:
    """Create or update .github/dependabot.yml with daily github-actions and limit >= 5."""
    import yaml

    if content:
        doc = yaml.safe_load(content) or {}
    else:
        doc = {"version": 2, "updates": []}

    doc.setdefault("version", 2)
    updates = doc.setdefault("updates", [])

    actions_entry = None
    for entry in updates:
        if entry.get("package-ecosystem") == "github-actions":
            actions_entry = entry
            break

    if actions_entry is None:
        actions_entry = {
            "package-ecosystem": "github-actions",
            "directory": "/",
            "schedule": {"interval": "daily"},
            "open-pull-requests-limit": 5,
            "assignees": [owner],
        }
        updates.append(actions_entry)
    else:
        actions_entry.setdefault("directory", "/")
        actions_entry.setdefault("schedule", {})["interval"] = "daily"
        if int(actions_entry.get("open-pull-requests-limit", 0)) < 5:
            actions_entry["open-pull-requests-limit"] = 5
        actions_entry.setdefault("assignees", [owner])

    return yaml.safe_dump(doc, sort_keys=False)


def enable_dependabot_security(repo: str, alerts_on: bool, fixes_on: bool) -> None:
    if not alerts_on:
        run_gh(["api", "-X", "PUT", f"repos/{repo}/vulnerability-alerts"])
    if not fixes_on:
        run_gh(["api", "-X", "PUT", f"repos/{repo}/automated-security-fixes"])


def open_dependabot_pr(repo: str, default_branch: str, new_content: str, file_sha: Optional[str]) -> str:
    """Create a branch, commit .github/dependabot.yml, and open a PR."""
    branch = "chore/dependabot-daily-actions"
    base_sha = run_gh(["api", f"repos/{repo}/git/ref/heads/{default_branch}", "--jq", ".object.sha"]).stdout.strip()

    # Create or reset branch
    ref_check = run_gh(["api", f"repos/{repo}/git/ref/heads/{branch}"], check=False)
    if ref_check.returncode == 0:
        run_gh(["api", "-X", "PATCH", f"repos/{repo}/git/refs/heads/{branch}", "-f", f"sha={base_sha}", "-F", "force=true"])
    else:
        run_gh(["api", "-X", "POST", f"repos/{repo}/git/refs", "-f", f"ref=refs/heads/{branch}", "-f", f"sha={base_sha}"])

    encoded = base64.b64encode(new_content.encode("utf-8")).decode("ascii")
    put_args = [
        "api", "-X", "PUT", f"repos/{repo}/contents/.github/dependabot.yml",
        "-f", "message=chore(deps): configure daily github-actions Dependabot updates",
        "-f", f"content={encoded}",
        "-f", f"branch={branch}",
    ]
    if file_sha:
        put_args.extend(["-f", f"sha={file_sha}"])
    run_gh(put_args)

    pr_proc = run_gh([
        "pr", "create",
        "--repo", repo,
        "--head", branch,
        "--base", default_branch,
        "--title", "chore(deps): configure daily github-actions Dependabot updates",
        "--body", "Configures `.github/dependabot.yml` to check `github-actions` daily with `open-pull-requests-limit: 5` so action releases are picked up promptly.",
    ], check=False)
    if pr_proc.returncode == 0:
        return pr_proc.stdout.strip()
    return f"branch {branch} updated (PR may already exist)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit and configure Dependabot across non-forked GitHub repos.")
    parser.add_argument("--apply", action="store_true", help="Enable alerts/security-fixes and open PRs for dependabot.yml")
    parser.add_argument("--exclude", default="", help="Comma-separated list of repo names (owner/repo or repo) to skip")
    parser.add_argument("--limit", type=int, default=200, help="Max repositories to list (default: 200)")
    args = parser.parse_args()

    excludes = {x.strip() for x in args.exclude.split(",") if x.strip()}
    owner = get_authenticated_user()
    repos = list_source_repos(limit=args.limit)

    print(f"Authenticated user: {owner} | Non-forked active repos found: {len(repos)}")
    print("-" * 100)
    print(f"{'Repository':<38} {'Vis':<8} {'Alerts':<7} {'SecFix':<7} {'Workflows':<10} {'Actions Dependabot'}")
    print("-" * 100)

    for r in repos:
        full_name = r["nameWithOwner"]
        short_name = full_name.split("/", 1)[-1]
        if full_name in excludes or short_name in excludes:
            print(f"{full_name:<38} {'SKIP':<8} {'-':<7} {'-':<7} {'-':<10} excluded")
            continue

        vis = "private" if r.get("isPrivate") else "public"
        alerts = check_endpoint_204(f"repos/{full_name}/vulnerability-alerts")
        sec_fixes = check_automated_security_fixes(full_name)
        workflows = has_workflows(full_name)
        yml_content, yml_sha = get_dependabot_yml(full_name)
        info = analyze_dependabot_yml(yml_content)

        if not workflows:
            dep_status = "no .github/workflows"
        elif info["compliant"]:
            dep_status = f"OK ({info['interval']}, limit={info['pr_limit']})"
        elif info["has_actions"]:
            dep_status = f"NEEDS UPDATE ({info['interval']}, limit={info['pr_limit']})"
        elif info["present"]:
            dep_status = "MISSING github-actions entry"
        else:
            dep_status = "MISSING dependabot.yml"

        print(
            f"{full_name:<38} {vis:<8} "
            f"{'YES' if alerts else 'NO':<7} "
            f"{'YES' if sec_fixes else 'NO':<7} "
            f"{'YES' if workflows else 'NO':<10} {dep_status}"
        )

        if args.apply:
            if not alerts or not sec_fixes:
                enable_dependabot_security(full_name, alerts, sec_fixes)
                print(f"  -> Enabled Dependabot alerts/security-fixes on {full_name}")
            if workflows and not info["compliant"]:
                default_branch = (r.get("defaultBranchRef") or {}).get("name") or "main"
                new_yml = build_updated_dependabot_yml(yml_content, owner)
                pr_result = open_dependabot_pr(full_name, default_branch, new_yml, yml_sha)
                print(f"  -> Dependabot PR: {pr_result}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
