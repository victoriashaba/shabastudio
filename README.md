# SHABASTUDIO: AI-assisted video editing system

A reusable FFmpeg-based editing pipeline for talking-head videos, tutorials and YouTube long-form, run from Claude Code in the cloud and controlled from a phone.

> **This repository is public.** Only code, configuration and documentation are committed. Footage, transcripts, previews and exports stay in the temporary cloud workspace. `.gitignore` enforces this.

## Folder structure

```
footage/raw/         original camera footage            (not in Git)
footage/broll/       B-roll clips                       (not in Git)
footage/references/  style references                   (not in Git)
assets/logos/        brand logos (public brand assets)
assets/fonts|music|sfx|luts|overlays/  licensed assets  (not in Git)
transcripts/         word-level transcripts and captions (not in Git)
scripts/             pipeline scripts
previews/            low-resolution review renders      (not in Git)
exports/             final MP4 deliverables             (not in Git)
config/              brand kit, export presets, project template
docs/                environment report and workflow notes
```

## Scripts

| Script | What it does |
|---|---|
| `scripts/env_check.sh` | Reports CPU, RAM, disk, FFmpeg features, transcription tools and fonts |
| `scripts/fetch_drive.sh <id> <name.mp4> [bytes]` | Downloads one of your Drive files through the Drive API (resumable), then checks it |
| `scripts/probe_media.py <file> [--full-decode]` | Confirms a file is a playable video: streams, rotation, frame rate, HDR, faststart, decode test |
| `scripts/transcribe.py <file> [--start --end]` | Word-level transcript (JSON + SRT + TXT) with faster-whisper, free and local |

## Configuration

* `config/brand.json`: SHABASTUDIO colours (purple, lilac, white, black), typography, caption style and platform safe zones.
* `config/export_presets.json`: 9:16 (Reels/TikTok/Shorts), 16:9 (YouTube), 1:1 and a quick 540p review preset.
* `config/project.template.json`: per-edit settings. Copy it to `config/local.<name>.json`; local files are never committed.

## Workflow

1. **Ingest:** `fetch_drive.sh` brings the raw file in, and `probe_media.py` confirms it plays.
2. **Transcribe:** word-level timestamps for cuts and captions.
3. **Edit plan:** choose the segment, remove silences and filler words, plan the hook, B-roll and branding.
4. **Preview:** a fast 540p render, sent to the phone for review.
5. **Final export:** a branded MP4 at the platform preset, loudness-normalised to −14 LUFS.
6. **Deliver:** a file card in the Claude app, or a private upload to your own Google Drive.

See `docs/ENVIRONMENT.md` for verified capabilities and limits.
