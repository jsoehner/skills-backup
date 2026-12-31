# Frequently Asked Questions (FAQ)

## `ppt-designer` Skill

### How does `ppt-designer` choose different layouts and color schemes automatically?
`ppt-designer` includes a **Subject-to-Theme & Template Auto-Routing Matrix** in [ppt-designer/SKILL.md](../ppt-designer/SKILL.md) backed by 11 themes (`ppt-designer/assets/themes.json`), 14 native layouts, and 4 starter blueprints under `ppt-designer/templates/`:
- **Threat Models & Security Gates** → `threat-obsidian` + `risk_verdict_split` (semantic mint/amber contrast cards + Verdict banner + *"The Real Decision"* bar)
- **Cryptography, AI & Systems Engineering** → `quantum-midnight` + `engineering_infographic` (5-step top ribbon + bespoke hero graphic + stacked insight cards + runtime floors strip)
- **Executive Storytelling & Plain-English Risk Briefs** → `editorial-crimson` / `editorial-warm` + `two_column_visual`
- **Strategy, KPIs & Roadmaps** → `executive-navy` / `ocean-analytics` / `emerald-growth` + rotating `kpi_dashboard`, `chart_and_insights`, `comparison_matrix`, and `process_timeline` layouts

### How do inline numeric footnotes work without a separate Appendix slide?
Define references once in the top-level `"references"` object of `deck_spec.json` (`{"1": {"label": "NIST IR 8547 (2026)", "url": "https://..."}}`) and embed `[^1]`, `[^2]` anywhere in titles, bullets, tables, or `small_print`. `scripts/generate_deck.py` automatically:
1. Renders each `[^n]` as a **clickable superscript** (`baseline="30000"`).
2. Populates an ultra-compact (~0.24" tall), numerically sorted **per-slide hyperlinked footnote bar** along the bottom margin (`[1] Label · [2] Label ...`).
3. Overrides the Slide Master `<a:hlink>` XML color to `#38BDF8` on dark themes so links stay crisp and legible in PowerPoint and LibreOffice.

### How do I use my organization's corporate font (such as `Scotia`)?
Pass `--font Scotia` on the CLI or set `"font": "Scotia"` at the deck or slide level in `deck_spec.json` (or use the built-in `scotia-executive` theme). Every text run, pill box, small-print strip, and footnote is tagged with `typeface="Scotia"` in the OOXML so PowerPoint renders it natively on corporate workstations. For native Linux LibreOffice preview rendering, copy `Scotia*.ttf` into `~/.local/share/fonts/` and run `fc-cache -f`.

### Can a single presentation mix multiple themes and visual styles?
Yes. Set `"theme"` on any individual slide inside `slides[]` (e.g., `quantum-midnight` for a dramatic full-bleed opener, `pastel-studio` for airy summary/workstream slides, `editorial-warm` for a Bento deep dive, and `executive-navy` or `morandi-editorial` for the closing playbook). See `ppt-designer/templates/executive_signature_mix.json` for a ready-to-use multi-theme blueprint.

### How does `ppt-designer` prevent cropped hero graphics and overcrowded text boxes?
- **Aspect-Crop Safety Guard**: `icon_renderer.py` automatically switches from center-crop to aspect-preserving `contain` when target/source aspect ratios differ by more than `1.75×`, and `hero_banner_pros_cons` aligns full uncropped illustrations cleanly beside framing copy and metric pills.
- **Organic Sizing & 5-Second Rule Gate**: Cards and pills auto-scale typography (`_auto_font_size`) to fill containers cleanly without hollow voids, and `gate_check.py` warns when any slide exceeds 185 Plane 1/2 body words so deep prose is offloaded to `speaker_notes` or `small_print`.

### Do I need to manually install `python-pptx` or `Pillow`?
No. All scripts in `ppt-designer/scripts/` embed PEP 723 dependency metadata, so running `uv run ppt-designer/scripts/generate_deck.py ...` resolves `python-pptx`, `Pillow`, and `lxml` automatically.

### What if LibreOffice (`soffice`) hangs or locks during `render_preview.py`?
Run with an isolated profile directory:
```bash
HOME=/tmp uv run ppt-designer/scripts/render_preview.py deck.pptx preview_out/
```

## `bitwarden-cli` Skill

### How can an AI agent use my Bitwarden secrets without me pasting them in chat?
Unlock Bitwarden in your own terminal and write the raw session key to your RAM-backed runtime directory (`chmod 600`, auto-cleared on reboot):
```bash
install -m 600 /dev/null "/run/user/$(id -u)/bw_session" && bw unlock --raw > "/run/user/$(id -u)/bw_session"
```
The agent reads the session file inside a subshell and injects fetched credentials directly into the target command's environment (`TARGET_SECRET="$(BW_SESSION="$(cat ...)" bw get password "<item>")" <cmd>`) without printing either the session key or the secret value.

### Why does `export BW_SESSION="..."` in my terminal not carry over to agent commands?
Each agent tool invocation runs in a fresh, isolated subshell, so environment variables exported in a separate interactive terminal are not inherited. Storing the session token in `/run/user/$(id -u)/bw_session` (`tmpfs`, `chmod 600`) bridges subshells without writing secrets to disk or Git.

### What should I do if I accidentally paste `BW_SESSION` into chat?
Treat it as exposed in the conversation history: immediately run `bw lock` to invalidate the session, then generate a fresh session locally with `bw unlock --raw > "/run/user/$(id -u)/bw_session"` without pasting the new token.

### When should I use Bitwarden Secrets Manager (`bws`) instead of `bw`?
Whenever you want least-privilege isolation. An unlocked `bw` session can access your full personal vault, whereas `bws` lets you scope a read-only Machine Account to a single project and specific secret IDs.

## `pi-llama-cpp-catalog` Skill

### Why does Pi's built-in `llama.cpp` provider throw `Server is not running in llama.cpp router mode`?
Pi's built-in `llama.cpp` extension requires every entry returned by `GET /models` to include a `status.value` string (router mode via `llama serve` without `-m`/`--model`). Single-model `llama-server` instances omit `status`, causing the error. The `llama-cpp-catalog.ts` extension detects both modes automatically.

### Why does a static `llama-cpp` provider in `models.json` stay stale after swapping GGUF models?
Custom providers defined only in `~/.pi/agent/models.json` have no `refreshModels()` hook, so Pi never re-queries `/v1/models` when the server loads a different model. Moving discovery into `~/.pi/agent/extensions/llama-cpp-catalog.ts` enables automatic startup discovery and live `/model` / `pi update --models` refreshes while surviving `pi update`.

### Why must `refreshModels(context)` check `context.allowNetwork`?
Pi calls `refresh({ allowNetwork: false })` immediately after `pi.registerProvider()`. Returning `cachedModels` (or the `models.json` fallback) with zero network I/O when `!context.allowNetwork || context.signal.aborted` prevents unnecessary requests and keeps offline startup from wiping the catalog.

### How does the extension prevent reasoning-effort template errors (e.g., Qwen4 rejecting `medium`)?
It queries `GET /props?model=<id>&autoload=false` and inspects `chat_template_caps.reasoning_effort_levels`. Only reported levels (such as `low`, `high`, `xhigh`) are mapped as enabled in `thinkingLevelMap`, unsupported levels are explicitly set to `null`, and `compat` is configured with `thinkingFormat: "chat-template"` and `chatTemplateKwargs` (`enable_thinking` and `reasoning_effort`).

### Why must `apiKey` be `"none"` instead of `""` for unauthenticated local `llama.cpp` servers?
Pi treats an empty string `""` as a missing API key and rejects the model with an authentication error. Setting `"apiKey": "none"` satisfies Pi's auth check while the extension omits the `Authorization` header on outbound HTTP requests.

## `narrated-slide-video` Skill

### Why does `edge-tts` fail with HTTP `403 Invalid response status`?
Older `edge-tts` releases (such as `7.2.7`) send an outdated `Sec-MS-GEC-Version` header to Microsoft's WebSocket endpoint. Upgrade to the latest release (`python -m pip install --upgrade edge-tts`, verified on `7.4.3`) and run a 1-second CLI smoke test before starting a multi-slide batch.

### How do I prevent losing progress when `edge-tts` drops with `close code 1006`?
Long multi-slide decks can trigger transient `1006` disconnects or rate limiting. Cache both `audio_XX_raw.mp3` and `boundaries_XX.json` per slide immediately after synthesis, retry with exponential backoff (`3, 6, 12, 20, 30, 45` seconds), and add a `1.5s` pause between slides so interrupted runs resume without re-synthesizing completed slides.

### How can I fix spoken pronunciation (e.g., `"KRIs"` as `"kay-R-eyes"`) without corrupting `.vtt` subtitles?
Separate speech normalization from caption formatting: `to_tts_text()` converts acronyms into phonetic strings before calling `edge-tts` (asserting zero unconverted tokens remain), and `to_display_caption()` reverse-maps `SentenceBoundary` cue text back to clean written tokens (`KRIs`, `KRI-01`, `49-KRI`) while asserting zero phonetic strings leak into `.vtt` or HTML `TIMELINE`.

### How does the pipeline prevent A/V and caption drift across 30+ minute slide videos?
Render all intermediate files in a local `C:\` scratch folder (never directly over SMB), pad each slide with `0.45s` leading silence and `1.25s` trailing silence (`48 kHz` stereo WAV) for clean HTML auto-pause boundaries, and probe each encoded `seg_XX.mp4` duration with `ffprobe` (rather than the WAV) to accumulate exact `start`/`end` timestamps.

## Skill Frontmatter & YAML Parsing

### Why does a skill fail to load with "Nested mappings are not allowed in compact mappings"?
This is a YAML frontmatter parse error, almost always caused by an **unquoted `description:` value that contains a colon-space (`: `) sequence** — most commonly the `Keywords: ...` segment appended to skill descriptions. YAML treats `key: value` inside a plain scalar as a nested mapping and rejects it. **Fix:** wrap the entire description value in double quotes (when it contains no double quotes or backslashes), e.g. `description: "... Keywords: foo, bar."`. Affected skills fixed to date: `jsi-build-verify`, `jsi-depend-manager`, `ppt-designer` (root and `skills/` copies).

### How can I verify all skill frontmatter parses before committing?
Run a repo-wide scan that parses every `SKILL.md` frontmatter block with `yaml.safe_load`:
```bash
python3 - <<'EOF'
import glob, yaml
for p in glob.glob('**/SKILL.md', recursive=True):
    txt = open(p).read()
    if txt.startswith('---'):
        try: yaml.safe_load(txt.split('---', 2)[1])
        except Exception as e: print('BROKEN:', p, e)
EOF
```
A clean run prints nothing. Note: when locating the `description:` line for scripted fixes, remember it is typically **line 3** (line 2 is `name:`), not line 2.

## Repository & Deployment

### How do I deploy newly added skills like `ppt-designer` to my local AI clients?
Run the cross-client restore script from the repository root:
```bash
./setup.sh --client gemini
./setup.sh --client claude
./setup.sh --client pi
```

### How are ADRs and the README catalog kept in sync?
Run `python3 scripts/update_readme.py`. It regenerates all `categories/*.md` indices and updates `README.md` with the latest 4 Architecture Decision Records linking to [docs/adr/README.md](adr/README.md).
