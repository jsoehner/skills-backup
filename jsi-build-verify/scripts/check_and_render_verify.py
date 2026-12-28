#!/usr/bin/env python3
"""Preflight audit and verify.yml renderer for jsoehner/jsi-build-verify."""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import zlib
from typing import Any

HARNESS_REPO = "jsoehner/jsi-build-verify"
PROVIDER_SECRETS = ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "PI_API_KEY")
MTLS_SECRETS = ("OSS_MTLS_CLIENT_CERT", "OSS_MTLS_CLIENT_KEY")


def run_gh(args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def resolve_latest_harness_release() -> tuple[str, str]:
    code, tag, err = run_gh(["api", f"repos/{HARNESS_REPO}/releases/latest", "--jq", ".tag_name"])
    if code != 0 or not tag:
        raise RuntimeError(f"Unable to fetch latest release for {HARNESS_REPO}: {err}")

    code, ref_json, err = run_gh(["api", f"repos/{HARNESS_REPO}/git/ref/tags/{tag}"])
    if code != 0:
        raise RuntimeError(f"Unable to resolve tag ref {tag}: {err}")
    ref = json.loads(ref_json)
    obj = ref["object"]
    if obj.get("type") == "tag":
        code, tag_json, err = run_gh(["api", f"repos/{HARNESS_REPO}/git/tags/{obj['sha']}"])
        if code != 0:
            raise RuntimeError(f"Unable to dereference annotated tag {tag}: {err}")
        sha = json.loads(tag_json)["object"]["sha"]
    else:
        sha = obj["sha"]

    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise RuntimeError(f"Resolved non-40-char SHA for {tag}: {sha}")
    return tag, sha


def audit_repo(repo: str) -> dict[str, Any]:
    code, meta_out, err = run_gh(["api", f"repos/{repo}"])
    if code != 0:
        raise RuntimeError(f"Unable to inspect repository {repo}: {err}")
    meta = json.loads(meta_out)
    default_branch = meta.get("default_branch", "main")
    is_fork = bool(meta.get("fork"))
    is_archived = bool(meta.get("archived"))

    tag, sha = resolve_latest_harness_release()

    # Check secrets
    s_code, s_out, _ = run_gh(["secret", "list", "--repo", repo, "--json", "name"])
    secrets: list[str] = []
    if s_code == 0 and s_out:
        secrets = [item["name"] for item in json.loads(s_out)]
    configured_llm_secrets = [s for s in PROVIDER_SECRETS if s in secrets]
    has_mtls = all(s in secrets for s in MTLS_SECRETS)

    # Check existing verify.yml
    v_code, v_out, _ = run_gh(["api", f"repos/{repo}/contents/.github/workflows/verify.yml"])
    verify_present = v_code == 0
    verify_sha_current = False
    verify_commit_mode = None
    if verify_present:
        content = base64.b64decode(json.loads(v_out)["content"]).decode("utf-8", errors="replace")
        verify_sha_current = sha in content
        m = re.search(r"^\s*commit_mode:\s*(\S+)", content, re.MULTILINE)
        verify_commit_mode = m.group(1) if m else "(default)"

    # Check branch protection & docs/adr
    bp_code, _, _ = run_gh(["api", f"repos/{repo}/branches/{default_branch}/protection"])
    branch_protected = bp_code == 0
    adr_code, _, _ = run_gh(["api", f"repos/{repo}/contents/docs/adr"])
    has_adr_dir = adr_code == 0

    return {
        "repo": repo,
        "default_branch": default_branch,
        "is_fork": is_fork,
        "is_archived": is_archived,
        "harness_latest_tag": tag,
        "harness_latest_sha": sha,
        "verify_yml_present": verify_present,
        "verify_yml_sha_current": verify_sha_current,
        "verify_yml_commit_mode": verify_commit_mode,
        "configured_llm_secrets": configured_llm_secrets,
        "missing_default_llm_secret": len(configured_llm_secrets) == 0,
        "has_trusted_oss_mtls": has_mtls,
        "branch_protected": branch_protected,
        "has_adr_dir": has_adr_dir,
        "needs_onboard_or_upgrade": (
            not verify_present or not verify_sha_current or verify_commit_mode == "report-only"
        ),
    }


def weekly_cron_for_repo(repo: str) -> str:
    """Return a deterministic weekly cron strictly inside 10pm-4am EST/EDT year-round.

    Strict year-round intersection of [22:00, 04:00] in EST (UTC-5 -> 03:00-09:00 UTC)
    and EDT (UTC-4 -> 02:00-08:00 UTC), with a 30-min build buffer before 04:00 EDT:
    03:00-07:29 UTC (270 minute slots/night) staggered across all 7 days (0-6).
    """
    h = zlib.crc32(repo.encode("utf-8"))
    day = h % 7
    offset_min = (h // 7) % 270  # 0..269 -> 03:00..07:29 UTC
    hour = 3 + (offset_min // 60)
    minute = offset_min % 60
    return f"{minute} {hour} * * {day}"


def render_verify_yml(repo: str, tag: str, sha: str, llm_secret: str, include_mtls: bool, include_pr: bool = False) -> str:
    cron_expr = weekly_cron_for_repo(repo)
    lines = [
        "name: JSI Build & Functional Verification",
        "",
        "on:",
        "  schedule:",
        f"    - cron: '{cron_expr}' # Weekly off-peak (03:00-07:29 UTC = 10pm-3:30am EST / 11pm-3:30am EDT)",
    ]
    if include_pr:
        lines.append("  pull_request:")
    lines.extend([
        "  workflow_dispatch:",
        "",
        "permissions:",
        "  contents: write",
        "  pull-requests: write",
        "",
        "jobs:",
        "  verify:",
        f"    uses: {HARNESS_REPO}/.github/workflows/jsi-build-verify.yml@{sha} # {tag}",
        "    with:",
        f"      workflow_ref: {sha}",
        "      commit_mode: auto",
        "      fail_on_error: true",
        f"      comment_on_pr: {'true' if include_pr else 'false'}",
        "    secrets:",
        f"      {llm_secret}: ${{{{ secrets.{llm_secret} }}}}",
    ])
    if include_mtls:
        lines.append("      OSS_MTLS_CLIENT_CERT: ${{ secrets.OSS_MTLS_CLIENT_CERT }}")
        lines.append("      OSS_MTLS_CLIENT_KEY: ${{ secrets.OSS_MTLS_CLIENT_KEY }}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit repo readiness and render verify.yml for jsi-build-verify.")
    parser.add_argument("--repo", required=True, help="Target GitHub repository (owner/repo)")
    parser.add_argument("--format", choices=["json", "yaml"], default="json")
    parser.add_argument("--with-pr", action="store_true", help="Also trigger on pull_request events (default: weekly schedule + workflow_dispatch only)")
    args = parser.parse_args()

    try:
        info = audit_repo(args.repo)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        print(json.dumps(info, indent=2))
        return 0

    llm_secret = info["configured_llm_secrets"][0] if info["configured_llm_secrets"] else "GEMINI_API_KEY"
    print(
        render_verify_yml(
            repo=args.repo,
            tag=info["harness_latest_tag"],
            sha=info["harness_latest_sha"],
            llm_secret=llm_secret,
            include_mtls=info["has_trusted_oss_mtls"],
            include_pr=args.with_pr,
        ),
        end="",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
