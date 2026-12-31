---
name: narrated-slide-video
description: >-
  Use this skill when creating or rebuilding narrated slide-deck videos (1080p MP4
  with embedded subtitles), synchronized WebVTT captions, and interactive HTML
  TIMELINE players using edge-tts and ffmpeg, or when fixing TTS pronunciation
  and edge-tts HTTP 403 / close-code 1006 failures.
---

# Narrated Slide Video Pipeline

Build or rebuild synchronized narrated slide presentations (`MP4` + `VTT` +
interactive `HTML` player) using `edge-tts`, `ffmpeg`, and `ffprobe`.

## Pre-Flight Checks

1. **Verify `edge-tts` connectivity before batch runs**:
   - If `edge-tts` returns `HTTP 403` (`Invalid response status`), check system
     clock alignment and upgrade `edge-tts`:
     `python -m pip install --upgrade edge-tts`
   - Run a 1-second smoke test before launching a multi-slide build:
     `edge-tts --text "Smoke test." --voice en-US-AndrewMultilingualNeural --write-media $env:TEMP\tts_smoke.mp3`
2. **Work in a local scratch directory**:
   - Never run multi-segment `ffmpeg` encodes directly over SMB/UNC shares.
   - Extract 1920x1080 PNG slide frames from any existing MP4 *before*
     modifying destination files.

## Pronunciation vs. Clean Captions

Keep spoken phonetics separate from visible captions and speaker notes:

1. **`to_tts_text(text)`**:
   - Map acronyms/symbols to phonetic speech (e.g., `\bKRIs\b` -> `kay-R-eyes`,
     `\bKRI-0?(\d+)\b` -> `kay-R-eye \1`, `\b(\d+)-KRI\b` -> `\1 kay-R-eye`,
     `\bKRI\b` -> `kay-R-eye`).
   - Normalize punctuation (`—` -> `, `, `×` -> ` times `, `→` -> ` to `).
   - Assert zero unconverted target tokens remain before calling `edge-tts`.
2. **`to_display_caption(cue_text)`**:
   - Reverse-map `SentenceBoundary` event text back to clean written tokens
     (`KRIs`, `KRI-01`, `49-KRI`, `KRI`).
   - Assert zero phonetic tokens leak into `.vtt` cues or HTML `TIMELINE`.

## Resilient `edge-tts` Synthesis

Long slide decks frequently encounter transient WebSocket `close code 1006`
drops or rate limiting:

- Use `boundary="SentenceBoundary"` to capture exact cue timestamps (`offset`
  and `duration` in 100-ns ticks -> divide by `10_000_000`).
- Cache `audio_XX_raw.mp3` and `boundaries_XX.json` per slide immediately after
  synthesis so interrupted runs resume cleanly.
- Retry failed slides with exponential backoff (`3, 6, 12, 20, 30, 45` seconds)
  and add a `1.5s` pause between slides.

## Drift-Free Video Assembly

1. **Pad audio**: Add `0.45s` leading silence and `1.25s` trailing silence into
   `48000 Hz` stereo PCM WAV (`adelay=450|450,apad=pad_dur=1.25`) so HTML
   auto-pause boundaries do not clip speech.
2. **Encode uniform segments**: Encode each slide from `slide_XX.png` +
   `audio_XX_padded.wav` with identical parameters (`libx264`, `-tune stillimage`,
   `-r 10`, `yuv420p`, `aac -b:a 192k -ar 48000 -ac 2`).
3. **Measure encoded MP4 duration**: Probe `seg_XX.mp4` (not the WAV) with
   `ffprobe` to accumulate `slide_start` / `slide_end` and offset
   `SentenceBoundary` cues by `slide_start + 0.45`. Clamp each cue end to
   `<= slide_end - 0.15` and non-overlapping with the next cue.
4. **Concatenate & mux**:
   - Write `<output>.vtt`.
   - Concatenate `seg_XX.mp4` with `-c:v copy -c:a copy`, mux `.vtt` as
     `-c:s mov_text -metadata:s:s:0 language=eng`, and enable `-movflags +faststart`.
5. **Update HTML player**: Replace `const TIMELINE = {...};` in the HTML player
   with the new `totalDuration`, `slides`, and `cues` JSON.

## Verification Checklist

Before publishing from scratch to the destination folder:

- `ffprobe` on the final MP4 confirms 3 streams (`h264` 1920x1080, `aac` 48000 Hz
  stereo, `mov_text` `eng`) and `abs(mp4_duration - totalDuration) < 0.5s`.
- VTT starts with `WEBVTT`, all cue timestamps are strictly monotonic and
  non-overlapping, and no phonetic strings (`kay-R-eye`) appear in VTT or HTML.
- HTML `const TIMELINE = ...;` parses cleanly as JSON with expected slide count
  and non-empty `cues`.
- Destination file sizes and timestamps match scratch after copy.
