#!/usr/bin/env bash
# Download one of YOUR Google Drive files into footage/raw/ as a real video file,
# then check it with ffprobe.
#
# Usage:  scripts/fetch_drive.sh <drive-file-id> <output-name.mp4> [expected-bytes]
#
# How the login works: the Drive API (www.googleapis.com) needs a short-lived,
# read-only Google token. It is saved once as a network secret for this cloud
# environment, and the session proxy adds it to the request. This script never
# sees, prints or stores the token, and nothing here changes Drive sharing.
# Downloads resume if the connection drops.
set -euo pipefail

FILE_ID="${1:?usage: fetch_drive.sh <drive-file-id> <output-name.mp4> [expected-bytes]}"
OUT_NAME="${2:?usage: fetch_drive.sh <drive-file-id> <output-name.mp4> [expected-bytes]}"
EXPECT="${3:-}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/footage/raw/$OUT_NAME"
PART="$DEST.part"
URL="https://www.googleapis.com/drive/v3/files/${FILE_ID}?alt=media&supportsAllDrives=true"

if [[ -f "$DEST" ]]; then
  echo "Already downloaded: $DEST"
else
  for attempt in 1 2 3 4 5; do
    echo "Download attempt $attempt -> $PART"
    set +e
    curl --fail --location --continue-at - --retry 3 --retry-delay 10 --retry-all-errors \
         --output "$PART" "$URL"
    rc=$?
    set -e
    if [[ $rc -eq 0 ]]; then
      mv "$PART" "$DEST"
      break
    fi
    if [[ $rc -eq 22 ]]; then
      echo "Drive refused the request (HTTP error). The token may be missing or expired (401/403)," >&2
      echo "or the file ID is wrong (404). Partial file kept at $PART for resuming." >&2
      exit 22
    fi
    echo "Connection problem (curl exit $rc); resuming..." >&2
  done
fi

[[ -f "$DEST" ]] || { echo "Download did not complete." >&2; exit 1; }

PROBE_ARGS=("$DEST" --json "$DEST.probe.json")
[[ -n "$EXPECT" ]] && PROBE_ARGS+=(--expect-bytes "$EXPECT")
python3 -I "$ROOT/scripts/probe_media.py" "${PROBE_ARGS[@]}"
