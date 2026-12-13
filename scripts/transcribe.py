#!/usr/bin/env python3
"""Word-level transcription with faster-whisper (free, runs locally on the CPU).

Usage:
    python3 -I scripts/transcribe.py FILE [--start 00:00:05 --end 00:00:35]
                                          [--model large-v3-turbo] [--language en]

Writes into transcripts/:
    <name>.words.json   segments with per-word start/end times (for silence cuts and captions)
    <name>.srt          sentence-level subtitles
    <name>.txt          plain text
Times are relative to --start when a segment is given.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

# Hugging Face's Xet transfer hosts are not on this environment's allowlist; plain HTTPS downloads are.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "models")
OUT_DIR = os.path.join(ROOT, "transcripts")

# Words Whisper tends to mishear; the prompt nudges the spelling.
DEFAULT_PROMPT = ("SHABASTUDIO, Shaba Studio, Shaba Victoria. AI photography, AI video, "
                  "Higgsfield, Seedance, Gemini, ChatGPT, Claude, CapCut, Suno, prompt, masterclass.")


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def extract_audio(src, start, end, dst):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
    if start:
        cmd += ["-ss", start]
    cmd += ["-i", src]
    if end:
        cmd += ["-t", f"{to_seconds(end) - to_seconds(start or 0):.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst]
    subprocess.run(cmd, check=True)


def load_wav(path):
    """16 kHz mono PCM WAV -> float32 array. Passing an array skips faster-whisper's PyAV
    decoder, which is incompatible with newer PyAV releases."""
    import wave
    import numpy as np
    with wave.open(path, "rb") as w:
        pcm = w.readframes(w.getnframes())
    return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0


def to_seconds(ts):
    parts = [float(p) for p in str(ts).split(":")]
    while len(parts) < 3:
        parts.insert(0, 0.0)
    h, m, s = parts
    return h * 3600 + m * 60 + s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--start", help="segment start, e.g. 00:01:05.5")
    ap.add_argument("--end", help="segment end")
    ap.add_argument("--model", default="large-v3-turbo",
                    help="large-v3-turbo (accurate, default) | small (faster) | medium")
    ap.add_argument("--language", default=None, help="e.g. en; omit to auto-detect")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT, help="spelling hints for names and tools")
    ap.add_argument("--name", help="output base name (default: input file name)")
    args = ap.parse_args()

    from faster_whisper import WhisperModel

    os.makedirs(OUT_DIR, exist_ok=True)
    base = args.name or os.path.splitext(os.path.basename(args.file))[0]
    if args.start or args.end:
        base += f"_{(args.start or '0').replace(':', '-')}_{(args.end or 'end').replace(':', '-')}"

    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "audio.wav")
        extract_audio(args.file, args.start, args.end, wav)

        audio = load_wav(wav)

        t0 = time.time()
        model = WhisperModel(args.model, device="cpu", compute_type="int8", download_root=MODELS)
        segments, info = model.transcribe(
            audio, language=args.language, word_timestamps=True, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 300},
            initial_prompt=args.prompt, beam_size=5, condition_on_previous_text=False)

        result = {"source": os.path.relpath(args.file, ROOT), "start_offset": args.start or "0",
                  "model": args.model, "language": info.language,
                  "language_probability": round(info.language_probability, 3),
                  "audio_duration_s": round(info.duration, 3), "segments": []}
        for seg in segments:
            result["segments"].append({
                "start": round(seg.start, 3), "end": round(seg.end, 3), "text": seg.text.strip(),
                "words": [{"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3),
                           "prob": round(w.probability, 3)} for w in (seg.words or [])],
            })
        elapsed = time.time() - t0

    stem = os.path.join(OUT_DIR, base)
    with open(stem + ".words.json", "w") as fh:
        json.dump(result, fh, indent=2, ensure_ascii=False)
    with open(stem + ".srt", "w") as fh:
        for i, s in enumerate(result["segments"], 1):
            fh.write(f"{i}\n{srt_time(s['start'])} --> {srt_time(s['end'])}\n{s['text']}\n\n")
    with open(stem + ".txt", "w") as fh:
        fh.write("\n".join(s["text"] for s in result["segments"]) + "\n")

    n_words = sum(len(s["words"]) for s in result["segments"])
    low = [w for s in result["segments"] for w in s["words"] if w["prob"] < 0.5]
    print(f"Transcribed {result['audio_duration_s']} s in {elapsed:.0f} s | language {result['language']} "
          f"({result['language_probability']}) | {len(result['segments'])} segments, {n_words} words, "
          f"{len(low)} low-confidence")
    print(f"Wrote {stem}.words.json, .srt, .txt")


if __name__ == "__main__":
    sys.exit(main())
