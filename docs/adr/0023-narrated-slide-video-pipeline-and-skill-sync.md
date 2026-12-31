# 0023. `narrated-slide-video` Pipeline and Cross-Client Skill Synchronization

Date: 2026-12-31
Status: Accepted

## Context

Rebuilding narrated slide-deck videos (1080p MP4 with embedded subtitles, synchronized `.vtt` captions, and interactive HTML `TIMELINE` players) using `edge-tts` and `ffmpeg` surfaced four recurring engineering failure modes:

1. **Client Token Staleness (HTTP 403)**: Older `edge-tts` releases (`7.2.7`) fail against Microsoft's read-aloud WebSocket endpoint with HTTP `403` due to an outdated `Sec-MS-GEC-Version` header.
2. **Transient WebSocket Drops (Close Code 1006)**: Multi-slide synthesis runs frequently encounter intermittent `close code 1006` disconnects or rate limiting mid-deck, forcing full restarts when intermediate results are not cached.
3. **Spoken Phonetics vs. Clean Written Captions**: Domain acronyms (such as `KRIs` and `KRI-##`) require phonetic spelling (`"kay-R-eyes"`, `"kay-R-eye 13"`) for natural TTS synthesis, whereas `.vtt` captions and HTML speaker notes must preserve clean written acronyms.
4. **SMB I/O Latency and Concatenation Drift**: Running multi-segment `ffmpeg` encodes directly over SMB/UNC shares slows rendering, and accumulating slide timestamps from WAV durations instead of encoded MP4 segment durations introduces cumulative A/V and subtitle drift over long presentations.

Additionally, newly authored and client-local skills in `~/.gemini/config/skills` needed to be synchronized back into `skills-backup` for cross-workstation durability.

## Decision

1. **Codify the `narrated-slide-video` Global Skill**:
   - Require pre-flight `edge-tts` upgrades (`python -m pip install --upgrade edge-tts`) and a 1-second CLI smoke test before batch synthesis.
   - Cache per-slide `audio_XX_raw.mp3` and `boundaries_XX.json` immediately after synthesis, retry with exponential backoff (`3, 6, 12, 20, 30, 45` seconds), and pause `1.5s` between slides.
   - Enforce a two-way text transform: `to_tts_text()` (with zero-unconverted-token assertion) for speech synthesis and `to_display_caption()` (with zero-phonetic-leak assertion) for `SentenceBoundary` cues.
   - Render all intermediates in a local `C:\` scratch folder, pad `0.45s` lead-in / `1.25s` tail silence (`48 kHz` stereo WAV), probe encoded `seg_XX.mp4` durations with `ffprobe` for exact cumulative timestamps, mux `.vtt` as `mov_text` (`eng`), and update `const TIMELINE = {...};` in the HTML player.
2. **Synchronize Local Gemini Skills to `skills-backup`**:
   - Run `python scripts/sync.py save --client gemini` to back up `narrated-slide-video` and newly added client skills into `skills-backup`.

## Pipeline Architecture

```mermaid
flowchart LR
  A["1. Extract 1080p Slide PNGs (Local Scratch)"] --> B["2. to_tts_text() Phonetic Transform"]
  B --> C["3. edge-tts + Cache & Backoff (MP3 + SentenceBoundary)"]
  C --> D["4. Pad WAV (0.45s Lead / 1.25s Tail) & Encode seg_XX.mp4"]
  D --> E["5. ffprobe seg_XX.mp4 Exact Durations"]
  E --> F["6. to_display_caption() -> VTT + mov_text MP4 + HTML TIMELINE"]
```

## Consequences

- **Positive**:
  - Eliminates lost synthesis progress on transient `1006` disconnects and prevents `403` batch failures via pre-flight verification.
  - Guarantees clean, readable `.vtt` and HTML captions while delivering accurate spoken pronunciation.
  - Keeps cumulative A/V and caption drift near zero (`0.021s` across 34+ minutes / 17 slides).
- **Negative / Tradeoffs**:
  - Sequential per-slide synthesis with `1.5s` inter-slide pacing trades raw throughput for reliability against Bing TTS rate limits.

## Verification

- Verified `edge-tts` `7.4.3` smoke test and full 17-slide synthesis/assembly with `0.021s` MP4-to-`TIMELINE` drift.
- Verified `narrated-slide-video/SKILL.md` YAML frontmatter and repo-wide `**/SKILL.md` parsing via `yaml.safe_load`.
