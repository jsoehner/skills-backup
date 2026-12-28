# ADR-0021: `pi-llama-cpp-catalog` Dynamic Pi Harness Model Catalog Refresh for Single-Model & Router-Mode `llama.cpp`

- **Status:** Accepted
- **Date:** 2026-12-28
- **Deciders:** Jeff Soehner
- **Related:** [ADR-0008](0008-hyphenated-naming-convention.md), [ADR-0011](0011-categorical-skill-organization.md), [ADR-0016](0016-fork-guardrail-and-preflight-memory-protocol.md), `chroma:pi_harness_llamacpp_single_model_catalog_refresh`, `chroma:piolium_vvah_local_llamacpp_windows_invocation`

## Context
Connecting the Pi harness (`pi` v1.12.0+) to a local `llama.cpp` OpenAI-compatible server surfaces three recurring failure modes:

1. **Router-mode assumption in built-in provider:** Pi's built-in `llama.cpp` extension validates `typeof candidate.status?.value === "string"` on every entry in `GET /models`. Single-model `llama-server` instances omit `status`, causing `Server is not running in llama.cpp router mode`.
2. **No refresh hook for static `models.json` entries:** Custom providers defined only in `~/.pi/agent/models.json` (e.g., `llama-cpp`) have no `refreshModels()` callback, so swapping GGUF models leaves `models.json` and `settings.json` permanently stale.
3. **Strict chat-template reasoning effort levels:** Models such as Qwen4 advertise `chat_template_caps.reasoning_effort_levels: ["low", "high", "xhigh"]` and reject `["minimal", "medium", "max"]`. Stale `modelThinkingLevels` values (such as `"medium"`) or missing `chatTemplateKwargs` trigger chat-template errors.

## Decision
Standardize on a self-contained runbook skill, `pi-llama-cpp-catalog` ([pi-llama-cpp-catalog/SKILL.md](../../pi-llama-cpp-catalog/SKILL.md)), prescribing a durable user-level Pi extension at `~/.pi/agent/extensions/llama-cpp-catalog.ts` (never patching `~/.pi/agent/install/releases/`, which `pi update` overwrites):

1. **Dual-Mode Discovery (`single-model` & `router`):** Fetch `GET /v1/models` (falling back to `GET /models` on HTTP 404). When `status.value` is present, apply router-mode autoload/loaded/sleeping filtering; when omitted, include all non-decision-only entries with string `id` values.
2. **Non-Blocking Offline Safety (`allowNetwork` Guard):** Export an async factory with a bounded 4s startup fetch (skipped when `PI_OFFLINE` is set). In `refreshModels(context)`, immediately return `cachedModels` (or `models.json` fallback) when `!context.allowNetwork || context.signal.aborted`, preventing Pi's post-registration offline refresh from wiping the catalog.
3. **Dynamic Capability & Thinking-Level Mapping:** Query `GET /props?model=<id>&autoload=false` (never forcing model loads) to populate `contextWindow`, `maxTokens` (`Math.min(contextWindow, 32768)`), vision `input`, `thinkingLevelMap`, and `chat-template` `compat` kwargs (`enable_thinking` / `reasoning_effort`).
4. **Non-Empty Local API Key Invariant:** Default `apiKey` to `"none"` (never `""`, consistent with `chroma:piolium_vvah_local_llamacpp_windows_invocation`) and omit the `Authorization` header when `"none"` is set.
5. **Synced Offline Fallbacks:** Keep `~/.pi/agent/models.json` and `~/.pi/agent/settings.json` (`defaultModel`, `modelThinkingLevels`) aligned with the active model so `--offline` and `--no-extensions` remain functional.

## Visual Architecture

![Pi llama.cpp Dynamic Catalog Refresh Architecture](../images/pi-llama-cpp-catalog-architecture.png)

## Workflow Diagram

```mermaid
flowchart TD
    Start["Pi Harness Startup or /model Refresh"] --> Ext["llama-cpp-catalog.ts (async factory)"]
    Ext --> NetGuard{"allowNetwork & not PI_OFFLINE?"}
    NetGuard -->|"No (offline)"| Fallback["Return cachedModels or models.json Fallback"]
    NetGuard -->|"Yes"| FetchModels["GET /v1/models (fallback: GET /models on 404)"]
    FetchModels --> ModeCheck{"status.value present in data[]?"}
    ModeCheck -->|"Yes (Router Mode)"| RouterFilter["Check /props models_autoload; keep loaded, sleeping, or autoloadable"]
    ModeCheck -->|"No (Single-Model Mode)"| SingleFilter["Include all non-decision-only entries with string id"]
    RouterFilter --> FetchProps["GET /props?model=<id>&autoload=false"]
    SingleFilter --> FetchProps
    FetchProps --> MapCaps["Derive n_ctx, vision input, thinkingLevelMap & chatTemplateKwargs"]
    MapCaps --> LiveCatalog["Register live llama-cpp catalog (apiKey: 'none')"]
```

## Consequences
### Positive
- Works transparently across both single-model `llama-server` and router-mode `llama serve` deployments.
- Survives `pi update` cleanly because the extension lives under `~/.pi/agent/extensions/`.
- Prevents chat-template rejections by deriving supported reasoning-effort levels directly from `/props`.
- Keeps `--offline` startup fast and functional without stale-catalog wipeouts.

### Trade-offs & Mitigations
- Does not replicate Pi's built-in `/llama` load/unload UI; when router-mode management is desired, start `llama serve` without `-m`/`--model` (e.g., with `--models-dir <dir>`).
- Startup adds up to a 4s timeout if the local LLM host is unreachable while online; mitigate with `--offline` / `PI_OFFLINE=1` when working away from the LAN.
