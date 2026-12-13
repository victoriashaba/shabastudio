#!/usr/bin/env bash
# Re-runnable environment report for the SHABASTUDIO editing system.
# Run at the start of every new cloud session: containers are rebuilt, so
# installed tools and downloaded footage do not carry over between sessions.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

have() { command -v "$1" >/dev/null 2>&1; }
line() { printf '%-22s %s\n' "$1" "$2"; }

echo "== System =="
line "OS" "$(. /etc/os-release && echo "$PRETTY_NAME") ($(uname -m))"
line "CPU cores" "$(nproc)"
line "Memory" "$(free -h | awk '/^Mem:/{print $2" total, "$7" available"}')"
line "GPU" "$( (have nvidia-smi && nvidia-smi --query-gpu=name --format=csv,noheader) || ([ -d /dev/dri ] && echo "/dev/dri present") || echo "none (CPU encoding only)")"
line "Free disk (project)" "$(python3 -c "import shutil;print(f'{shutil.disk_usage(\"$ROOT\").free/1e9:.1f} GB')")"
line "Working directory" "$ROOT"

echo; echo "== Media tools =="
for t in ffmpeg ffprobe python3 node npm yt-dlp; do
  if have "$t"; then
    case "$t" in
      ffmpeg|ffprobe) v="$($t -version | head -1 | awk '{print $3}')";;
      python3) v="$(python3 --version | awk '{print $2}')";;
      node) v="$(node --version)";;
      npm) v="$(npm --version)";;
      *) v="$($t --version 2>/dev/null | head -1)";;
    esac
    line "$t" "OK $v"
  else
    line "$t" "missing"
  fi
done
ENCODERS="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
FILTERS="$(ffmpeg -hide_banner -filters 2>/dev/null)"
for f in libx264 libx265 aac; do
  grep -q " $f " <<<"$ENCODERS" && line "  encoder $f" "OK" || line "  encoder $f" "missing"
done
for f in drawtext subtitles loudnorm zscale tonemap xfade; do
  grep -q " $f " <<<"$FILTERS" && line "  filter $f" "OK" || line "  filter $f" "missing"
done

echo; echo "== Transcription =="
for m in faster_whisper whisper; do
  python3 -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('$m') else 1)" 2>/dev/null \
    && line "python: $m" "OK" || line "python: $m" "not installed"
done
ls "$ROOT"/models 2>/dev/null | sed 's/^/  model: /'

echo; echo "== Fonts =="
fc-list : family 2>/dev/null | grep -qi "^Inter" && line "Inter" "OK" || line "Inter" "missing"

echo; echo "== Project media =="
for d in footage/raw footage/broll footage/references previews exports transcripts; do
  n=$(find "$ROOT/$d" -type f ! -name .gitkeep 2>/dev/null | wc -l)
  s=$(du -sh "$ROOT/$d" 2>/dev/null | awk '{print $1}')
  line "$d" "$n file(s), $s"
done
