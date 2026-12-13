# Environment report: SHABASTUDIO editing system

Checked on 13 Dec 2026 in a Claude Code cloud session. Re-run `scripts/env_check.sh` at the start of each session, because every new session gets a fresh container.

## System

| Item | Result |
|---|---|
| OS | Ubuntu 24.04.5 LTS, x86_64 |
| CPU | 4 vCPU (Intel Xeon 2.3 GHz) |
| Memory | 15 GB RAM, no swap |
| GPU | None. All encoding and transcription run on the CPU |
| Free disk | About 60 GB (a fixed per-session allowance) |
| Working directory | `/home/user/shabastudio` |
| Persistence | **Temporary.** The container is reclaimed when the session ends or goes idle. Footage, previews and exports in it are lost unless delivered first. Only what is pushed to Git survives |

## Tools

| Tool | Status |
|---|---|
| FFmpeg / FFprobe 6.1.1 | Installed: libx264, libx265, AAC, Opus, SVT-AV1 |
| FFmpeg filters | drawtext, subtitles/ASS (libass), loudnorm, afftdn/arnndn (denoise), zscale + tonemap (HDR to SDR), xfade, zoompan, vidstab, lut3d |
| Python 3.13 | Installed, with numpy and Pillow |
| Node.js 22 / npm 10 | Installed |
| Fonts | Inter and Inter Display (all weights), DejaVu, Free fonts |
| Speech transcription | **faster-whisper 1.2.1** with the Whisper `large-v3-turbo` model (int8, CPU), stored in `models/` (1.6 GB, not in Git). Installed automatically in new sessions by the environment setup script; the model downloads on first use (about 1 minute) |
| yt-dlp | Not installed (YouTube is blocked by the network policy anyway) |

## Network (limited policy, cloud environment "shabastudio")

| Host | Status | Meaning |
|---|---|---|
| `www.googleapis.com` (Drive API) | Allowed. A temporary read-only token is saved as an environment network secret | Route for downloading Drive files |
| `drive.google.com`, `drive.usercontent.google.com` | Blocked | Share-link downloads do not work |
| `youtube.com` | Blocked | The reference video cannot be watched or downloaded here |
| `huggingface.co`, `us.aws.cdn.hf.co` (+ older HF CDN hosts) | Allowed | Whisper model downloads |
| PyPI, npm, GitHub | Allowed | Python and Node packages can be installed |

## Google Drive raw footage

* The Drive connector can see the file: an MP4 video owned by the user, **601.6 MB**.
* The connector returns file contents as base64 text inside the chat, so it is **not a usable route for a 600 MB video**.
* Workable route: the Drive API on `www.googleapis.com` with a **temporary read-only token**, saved through the secure credential form (never pasted in chat). `scripts/fetch_drive.sh` downloads with resume support and then checks the file with `scripts/probe_media.py`.
* No sharing permissions are changed and no file is made public.

## Getting the finished MP4 onto a phone

| Method | Status |
|---|---|
| File card in the Claude app (SendUserFile) | **Tested:** a 6-second 1080×1920 MP4 was delivered |
| Upload to the user's own Google Drive (private) | Available through the Drive connector; needs approval each time |
| Commit to GitHub | **Never.** The repository is public |

## Processing estimates (4 CPU cores)

* Branded 6-second 1080×1920 test card: rendered in 1.9 s.
* 15–30 s vertical export from 1080p source: roughly 20–60 s. A 4K or HEVC 10-bit HDR source may take 2–4× longer.
* faster-whisper: the model loads in about 10–60 s; a 30 s clip should take well under a minute on CPU.

## Known compatibility notes

* faster-whisper 1.2.1's built-in decoder fails with PyAV 19 (`metadata_errors` argument). `scripts/transcribe.py` avoids it: FFmpeg extracts 16 kHz mono audio and the samples go to Whisper directly.
* Hugging Face's Xet transfer protocol is turned off (`HF_HUB_DISABLE_XET=1`), so downloads use plain HTTPS through the allowed hosts.
