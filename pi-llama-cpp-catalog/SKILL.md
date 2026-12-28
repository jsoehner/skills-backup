---
name: pi-llama-cpp-catalog
description: >-
  Diagnoses and resolves Pi harness model catalog refresh, stale models.json entries,
  and thinking-level mismatches when connecting to a local llama.cpp server (single-model
  or router mode). Use when Pi fails to list, refresh, or invoke models from a local
  llama.cpp OpenAI-compatible endpoint.
---

# Pi Harness + Local llama.cpp Model Catalog Refresh

Use this runbook when the Pi harness (`pi`) shows stale models, throws
`Server is not running in llama.cpp router mode`, or fails with chat-template /
`reasoning_effort` errors against a local `llama.cpp` server.

## 1. Quick Diagnostic Checklist

Replace `<HOST:PORT>` with the local `llama.cpp` address (check `~/.pi/agent/models.json`).

1. **Inspect Pi config and version**:
   ```bash
   pi --version
   cat ~/.pi/agent/models.json
   cat ~/.pi/agent/settings.json
   ls -la ~/.pi/agent/extensions/
   ```
2. **Probe live server endpoints**:
   ```bash
   curl -sS -m 5 http://<HOST:PORT>/health
   curl -sS -m 5 http://<HOST:PORT>/v1/models
   curl -sS -m 5 http://<HOST:PORT>/models
   curl -sS -m 5 "http://<HOST:PORT>/props?autoload=false"
   ```
3. **Check whether Pi's built-in `llama.cpp` provider vs. custom `llama-cpp` provider is in use**:
   ```bash
   pi auth check --provider llama.cpp --json
   pi auth check --provider llama-cpp --json
   pi --list-models
   ```

## 2. Detect Server Mode & Root Cause

| Signal in `/models` response | Mode | Behavior |
|---|---|---|
| Every entry in `data[]` has `status.value` string | **Router mode** | Pi's built-in `llama.cpp` provider and `/llama` command work natively. |
| Entries in `data[]` omit `status` | **Single-model mode** | Pi's built-in `llama.cpp` provider throws `Server is not running in llama.cpp router mode`. |

- Static providers in `~/.pi/agent/models.json` have **no `refreshModels()` hook**, so they drift whenever the server loads a different GGUF model.
- Check `props.chat_template_caps.reasoning_effort_levels` and `reasoning_effort_rejected`. Models like Qwen4 reject `medium`, `minimal`, and `max`, causing failures if `settings.json` pins a rejected level.

## 3. Apply the Durable Fix

Never edit files under `~/.pi/agent/install/releases/` (overwritten by `pi update`).
Instead, use a user extension under `~/.pi/agent/extensions/`:

1. **Create or update `~/.pi/agent/extensions/llama-cpp-catalog.ts`**:
   - Read `providers["llama-cpp"].baseUrl` and `apiKey` from `~/.pi/agent/models.json` (respecting `PI_CODING_AGENT_DIR`, plus env overrides `LLAMA_CPP_BASE_URL` / `LLAMA_CPP_API_KEY`).
   - Normalize `serverUrl` (strip trailing `/` and `/v1`) and set `inferenceUrl = ${serverUrl}/v1`.
   - Always keep `apiKey` non-empty (default `"none"`, **never** `""`, so Pi does not reject authentication). Omit the `Authorization` header when `apiKey` is `"none"`.
   - Fetch `GET ${serverUrl}/v1/models` (fall back to `GET ${serverUrl}/models` on HTTP 404).
   - Detect mode:
     - **Router mode** (`status.value` present): check `props.models_autoload === true` if any model is `unloaded`; keep `loaded`, `sleeping`, or autoloadable non-failed `unloaded` models.
     - **Single-model mode** (`status` omitted): include every entry with a string `id`.
   - Skip decision-only models (`architecture.output_modalities` includes `"decisions"` without `"text"`).
   - For active/loaded/sleeping models, fetch `GET ${serverUrl}/props?model=${encodeURIComponent(id)}&autoload=false` (catch errors and fall back to `{}`).
   - Derive metadata per model:
     - `contextWindow`: `meta.n_ctx` → `props.default_generation_settings.n_ctx` → `meta.n_ctx_train` → `context_length` → `128000`
     - `maxTokens`: `Math.min(contextWindow, 32768)`
     - `input`: `["text", "image"]` if `architecture.input_modalities` includes `"image"` or `props.modalities.vision === true`, else `["text"]`
     - **Thinking / `compat` mapping (`thinkingFromProps`)**:
       - Base `compat`: `{ supportsDeveloperRole: false, supportsStore: false, supportsUsageInStreaming: true, supportsStrictMode: false, maxTokensField: "max_tokens", supportsReasoningEffort: false }`
       - If `chat_template_caps.reasoning_effort_levels` includes any of `minimal|low|medium|high|xhigh|max`: set `reasoning: true`, map each supported level to itself and unsupported ones to `null` (include `off: "none"` only if `"none"` is listed), and set `thinkingFormat: "chat-template"` with `chatTemplateKwargs: { enable_thinking: { $var: "thinking.enabled" }, reasoning_effort: { $var: "thinking.effort" } }`.
       - Else if `chat_template` contains `"enable_thinking"`: set `reasoning: true`, `thinkingLevelMap: { off: "off", minimal: null, low: null, medium: "medium", high: null, xhigh: null }`, and `thinkingFormat: "qwen-chat-template"`.
       - Else: `reasoning: false`.
   - Export an **async** factory that:
     - Performs an initial live fetch (4s timeout) unless `process.env.PI_OFFLINE` is set; on failure, leave `cachedModels` empty so startup falls back to `models.json`.
     - Calls `pi.registerProvider("llama-cpp", { ... })`, passing `models` only when `cachedModels.length > 0`.
     - Implements `refreshModels(context)`: when `!context.allowNetwork || context.signal.aborted`, return `cachedModels` (or `models.json` fallback) with **zero network I/O** so Pi's post-registration offline refresh never wipes the catalog.

2. **Sync offline fallbacks**:
   - Update `providers["llama-cpp"].models` in `~/.pi/agent/models.json` to match the active model, `thinkingLevelMap`, and `chat-template` `compat` settings (leave other providers untouched).
   - Update `defaultModel` and `modelThinkingLevels["llama-cpp/<model>"]` in `~/.pi/agent/settings.json` to a valid supported thinking level.

3. **Optional router-mode note**:
   - If the user wants Pi's built-in `/llama` load/unload UI (`llama.cpp` provider), instruct them to start `llama serve` without `-m`/`--model` (e.g., with `--models-dir <dir>`).

## 4. Verification

1. **Dynamic discovery & offline fallback**:
   ```bash
   pi --list-models
   pi --offline --list-models
   ```
   Confirm the active model appears with expected context window, max output, thinking, and image columns, and zero extension load errors.

2. **Live `refreshModels()` check via `ModelRuntime` + `jiti`**:
   Run a short Node check importing `createJiti` and `ModelRuntime` from the active Pi release (`~/.pi/agent/install/releases/<ver>/node_modules/`) to load `~/.pi/agent/extensions/llama-cpp-catalog.ts`, register the provider, and invoke:
   ```js
   await mr.refresh({ providers: ["llama-cpp"], allowNetwork: true, force: true });
   ```
   Confirm `{ aborted: false, errors: [] }` and the expected `thinkingLevelMap`.

3. **Live inference smoke test**:
   ```bash
   pi --no-session --no-tools --provider llama-cpp --model <MODEL_ID> --thinking <SUPPORTED_LEVEL> -p "Reply with exactly: PONG" < /dev/null
   ```
   Confirm it returns `PONG` without chat-template, auth, or reasoning-effort errors.

## 5. Workflow Diagram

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
