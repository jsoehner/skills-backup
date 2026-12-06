#!/usr/bin/env python3
"""
run_piolium_scoped.py - Run Piolium against a filtered temporary staging copy
that physically strips all paths matching .scanignore (plus .git and
node_modules), then copies the resulting piolium/ audit output back into the
target repository.

Supports forced local llama.cpp routing (--local-url + --model) with an
isolated local-only agent directory so sub-agents never hijack to cloud
providers (OpenRouter / Anthropic / OpenAI).

Stdlib-only, cross-platform (Windows & POSIX), symlink-safe.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ALWAYS_SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "security-scan",
    "security-remediation",
    "piolium",
    ".vvaharness",
}

CLOUD_ENV_VARS = [
    "OPENROUTER_API_KEY",
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_OAUTH_TOKEN",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "DEEPSEEK_API_KEY",
    "GROQ_API_KEY",
    "MISTRAL_API_KEY",
    "XAI_API_KEY",
]


def load_scanignore(repo: Path) -> list[str]:
    scanignore = repo / ".scanignore"
    if not scanignore.exists():
        return []
    patterns: list[str] = []
    for raw in scanignore.read_text(encoding="utf-8").splitlines():
        line = raw.strip().replace("\\", "/")
        if not line or line.startswith("#"):
            continue
        patterns.append(line)
    return patterns


def is_excluded(rel_posix: str, is_dir: bool, patterns: list[str]) -> bool:
    rel_clean = rel_posix.strip("/")
    parts = rel_clean.split("/")
    if any(p in ALWAYS_SKIP_DIRS for p in parts):
        return True
    for pat in patterns:
        pat_clean = pat.strip("/")
        if pat.endswith("/"):
            if rel_clean == pat_clean or rel_clean.startswith(pat_clean + "/"):
                return True
        else:
            if rel_clean == pat_clean or fnmatch.fnmatch(rel_clean, pat_clean) or fnmatch.fnmatch(parts[-1], pat_clean):
                return True
            if is_dir and rel_clean.startswith(pat_clean + "/"):
                return True
    return False


def stage_filtered_repo(repo: Path, staging: Path, patterns: list[str]) -> tuple[int, int]:
    copied = 0
    skipped = 0
    repo_resolved = repo.resolve(strict=True)

    for root, dirnames, filenames in os.walk(repo_resolved, followlinks=False):
        root_path = Path(root)
        rel_root = root_path.relative_to(repo_resolved).as_posix()
        rel_root = "" if rel_root == "." else rel_root

        # Prune excluded or symlinked directories in-place
        kept_dirs: list[str] = []
        for d in dirnames:
            d_path = root_path / d
            rel_d = f"{rel_root}/{d}" if rel_root else d
            if d_path.is_symlink() or is_excluded(rel_d, True, patterns):
                skipped += 1
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for f in filenames:
            f_path = root_path / f
            rel_f = f"{rel_root}/{f}" if rel_root else f
            if f_path.is_symlink() or is_excluded(rel_f, False, patterns):
                skipped += 1
                continue
            dest = staging / rel_f
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f_path, dest)
            copied += 1

    # Preserve repo-local piolium/KNOWLEDGE-BASE.md if present
    kb_src = repo_resolved / "piolium" / "KNOWLEDGE-BASE.md"
    if kb_src.is_file() and not kb_src.is_symlink():
        kb_dest = staging / "piolium" / "KNOWLEDGE-BASE.md"
        kb_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kb_src, kb_dest)

    return copied, skipped


def resolve_pi_command() -> list[str]:
    home = Path.home()
    launcher = home / ".pi" / "agent" / "bin" / "pi-launcher.js"
    if os.name == "nt" and launcher.is_file():
        return ["node", str(launcher)]
    pi_bin = shutil.which("pi")
    if pi_bin:
        return [pi_bin]
    raise FileNotFoundError("Could not find 'pi' CLI or ~/.pi/agent/bin/pi-launcher.js")


def resolve_piolium_package() -> Path:
    candidates = [
        Path.home() / ".pi" / "agent" / "npm" / "node_modules" / "@vigolium" / "piolium",
        Path.home() / "AppData" / "Roaming" / "npm" / "node_modules" / "@vigolium" / "piolium",
    ]
    for c in candidates:
        if (c / "extensions" / "piolium" / "index.ts").is_file():
            return c
    raise FileNotFoundError("Could not locate @vigolium/piolium package directory")


def build_local_agent_dir(base_tmp: Path, local_url: str, model_id: str) -> Path:
    agent_dir = base_tmp / "piolium-local-agent"
    (agent_dir / "session").mkdir(parents=True, exist_ok=True)
    models = {
        "providers": {
            "llama-cpp": {
                "api": "openai-completions",
                "apiKey": "none",
                "baseUrl": local_url,
                "models": [
                    {
                        "_launch": True,
                        "id": model_id,
                        "apiKey": "none",
                        "input": ["text"],
                        "reasoning": True,
                    }
                ],
            }
        }
    }
    settings = {
        "defaultProvider": "llama-cpp",
        "defaultModel": model_id,
        "defaultThinkingLevel": "medium",
    }
    (agent_dir / "models.json").write_text(json.dumps(models, indent=2), encoding="utf-8")
    (agent_dir / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    (agent_dir / "auth.json").write_text("{}", encoding="utf-8")
    return agent_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Piolium against a .scanignore-filtered staging copy.")
    parser.add_argument("--repo", required=True, help="Target repository directory")
    parser.add_argument("--mode", default="lite", choices=["lite", "balanced", "deep"], help="Piolium audit mode")
    parser.add_argument("--local-url", help="Local llama.cpp OpenAI-compatible URL (e.g. http://127.0.0.1:9931/v1)")
    parser.add_argument("--model", help="Model ID for --local-url (e.g. gemma-4-12b-it-Q6_K)")
    parser.add_argument("--concurrency", type=int, default=1, help="Piolium concurrency cap (default: 1)")
    parser.add_argument("--keep-staging", action="store_true", help="Keep temporary staging directory for inspection")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"ERROR: repo not found: {repo}", file=sys.stderr)
        return 2
    if args.local_url and not args.model:
        print("ERROR: --model is required when --local-url is set", file=sys.stderr)
        return 2

    patterns = load_scanignore(repo)
    pi_cmd = resolve_pi_command()
    piolium_pkg = resolve_piolium_package()

    tmp_root = Path(tempfile.mkdtemp(prefix="piolium-scoped-"))
    staging = tmp_root / "repo"
    staging.mkdir(parents=True, exist_ok=True)

    try:
        copied, skipped = stage_filtered_repo(repo, staging, patterns)
        print(f"[staging] {staging} (copied={copied} files, skipped={skipped} entries via .scanignore)")

        env = os.environ.copy()
        env["PIOLIUM_CONSOLE_STREAM"] = "1"
        env["PIOLIUM_CONCURRENCY"] = str(max(1, args.concurrency))

        cmd = [
            *pi_cmd,
            "--no-mcp",
            "--no-extensions",
            "-e",
            str(piolium_pkg / "extensions" / "piolium" / "index.ts"),
            "--skill",
            str(piolium_pkg / "skills"),
            "--prompt-template",
            str(piolium_pkg / "prompts"),
            "--offline",
        ]

        if args.local_url:
            agent_dir = build_local_agent_dir(tmp_root, args.local_url, args.model)
            for var in CLOUD_ENV_VARS:
                env.pop(var, None)
            env["PI_CODING_AGENT_DIR"] = str(agent_dir)
            cmd.extend(
                [
                    "--agent-dir",
                    str(agent_dir),
                    "--session-dir",
                    str(agent_dir / "session"),
                    "--provider",
                    "llama-cpp",
                    "--model",
                    args.model,
                    "--api-key",
                    "none",
                ]
            )
        else:
            default_agent = Path.home() / ".piolium" / "agent"
            env["PI_CODING_AGENT_DIR"] = str(default_agent)
            cmd.extend(["--agent-dir", str(default_agent), "--session-dir", str(default_agent / "session")])

        cmd.extend(["-p", f"/piolium-{args.mode} . --fresh"])
        print(f"[run] starting /piolium-{args.mode} in {staging}")
        proc = subprocess.run(cmd, cwd=str(staging), env=env, stdin=subprocess.DEVNULL)

        # Copy piolium/ output back into target repo
        staged_out = staging / "piolium"
        if staged_out.is_dir():
            dest_out = repo / "piolium"
            shutil.copytree(staged_out, dest_out, dirs_exist_ok=True)
            print(f"[out] synced Piolium report artifacts to {dest_out}")

        return proc.returncode
    finally:
        if not args.keep_staging:
            shutil.rmtree(tmp_root, ignore_errors=True)
        else:
            print(f"[staging] preserved at {tmp_root}")


if __name__ == "__main__":
    raise SystemExit(main())
