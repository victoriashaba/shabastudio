#!/usr/bin/env python3
"""Check that a media file is a real, playable video and summarise it.

Usage:
    python3 -I scripts/probe_media.py FILE [FILE ...] [--full-decode] [--expect-bytes N] [--json OUT]

Checks:
  * ffprobe can read the container, and it has a video stream (an audio stream is reported too)
  * duration, resolution, display rotation, frame rate (and variable frame rate)
  * codec, bit depth, and HDR transfer (HLG / PQ), so the edit can tone-map to SDR
  * whether the 'moov' atom is at the front (+faststart, for fast phone playback)
  * a decode test: the first 10 seconds by default, or the whole file with --full-decode
Exit code is 0 only if every file passes.
"""
import argparse
import json
import os
import subprocess
import sys
from fractions import Fraction

HDR_TRANSFERS = {"arib-std-b67": "HLG HDR", "smpte2084": "PQ / HDR10"}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def ffprobe(path):
    r = run(["ffprobe", "-v", "error", "-print_format", "json",
             "-show_format", "-show_streams", path])
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "ffprobe failed")
    return json.loads(r.stdout)


def rate(s):
    try:
        f = Fraction(s)
        return float(f) if f else None
    except (ValueError, ZeroDivisionError, TypeError):
        return None


def rotation(stream):
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            return int(sd["rotation"])
    tag = (stream.get("tags") or {}).get("rotate")
    return int(tag) if tag else 0


def moov_first(path):
    """True if the moov atom comes before mdat (fast start)."""
    try:
        with open(path, "rb") as fh:
            pos = 0
            size = os.path.getsize(path)
            while pos < size:
                fh.seek(pos)
                hdr = fh.read(16)
                if len(hdr) < 8:
                    return None
                box_size = int.from_bytes(hdr[:4], "big")
                box_type = hdr[4:8].decode("latin-1")
                if box_size == 1:
                    box_size = int.from_bytes(hdr[8:16], "big")
                if box_type == "moov":
                    return True
                if box_type == "mdat":
                    return False
                if box_size < 8:
                    return None
                pos += box_size
    except OSError:
        return None
    return None


def decode_test(path, full):
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if not full:
        cmd += ["-t", "10"]
    cmd += ["-i", path, "-map", "0:v:0", "-f", "null", "-"]
    r = run(cmd)
    errors = [l for l in r.stderr.splitlines() if l.strip()]
    return r.returncode == 0 and not errors, errors[:5]


def check(path, full=False, expect_bytes=None):
    report = {"file": path, "ok": False, "problems": [], "warnings": []}
    if not os.path.isfile(path):
        report["problems"].append("file not found")
        return report
    report["size_bytes"] = os.path.getsize(path)
    report["size_mb"] = round(report["size_bytes"] / 1e6, 1)
    if expect_bytes is not None and report["size_bytes"] != expect_bytes:
        report["problems"].append(
            f"size {report['size_bytes']} differs from expected {expect_bytes} (incomplete download?)")

    try:
        info = ffprobe(path)
    except RuntimeError as e:
        report["problems"].append(f"ffprobe could not read the file: {e}")
        return report

    fmt = info.get("format", {})
    report["container"] = fmt.get("format_name")
    report["duration_s"] = round(float(fmt.get("duration", 0) or 0), 3)
    report["overall_bitrate_mbps"] = round(int(fmt.get("bit_rate", 0) or 0) / 1e6, 2)

    v = next((s for s in info["streams"] if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)

    if not v:
        report["problems"].append("no video stream")
    else:
        rot = rotation(v)
        w, h = v.get("width"), v.get("height")
        dw, dh = (h, w) if abs(rot) in (90, 270) else (w, h)
        r_fps, avg_fps = rate(v.get("r_frame_rate")), rate(v.get("avg_frame_rate"))
        transfer = v.get("color_transfer")
        report["video"] = {
            "codec": v.get("codec_name"),
            "profile": v.get("profile"),
            "coded_size": f"{w}x{h}",
            "rotation_deg": rot,
            "display_size": f"{dw}x{dh}",
            "orientation": "vertical" if dh > dw else ("square" if dh == dw else "landscape"),
            "fps": round(avg_fps or r_fps or 0, 3),
            "variable_frame_rate": bool(r_fps and avg_fps and abs(r_fps - avg_fps) > 0.05),
            "pix_fmt": v.get("pix_fmt"),
            "bit_depth": 10 if "10" in (v.get("pix_fmt") or "") else 8,
            "color_primaries": v.get("color_primaries"),
            "color_transfer": transfer,
            "hdr": HDR_TRANSFERS.get(transfer, "SDR"),
        }
        if report["video"]["variable_frame_rate"]:
            report["warnings"].append("variable frame rate: will be conformed to a constant rate before editing")
        if transfer in HDR_TRANSFERS:
            report["warnings"].append(f"{HDR_TRANSFERS[transfer]} source: will be tone-mapped to SDR BT.709")

    if a:
        report["audio"] = {
            "codec": a.get("codec_name"),
            "sample_rate": int(a.get("sample_rate", 0) or 0),
            "channels": a.get("channels"),
            "layout": a.get("channel_layout"),
        }
    else:
        report["warnings"].append("no audio stream")

    if report["container"] and "mp4" in report["container"]:
        report["faststart"] = moov_first(path)

    if v:
        ok, errs = decode_test(path, full)
        report["decode_test"] = "whole file" if full else "first 10 s"
        report["decode_ok"] = ok
        if not ok:
            report["problems"].append("decode errors: " + " | ".join(errs))

    report["ok"] = not report["problems"]
    return report


def print_human(r):
    status = "PASS: playable" if r["ok"] else "FAIL"
    print(f"\n{status}  {r['file']}")
    if "size_mb" in r:
        print(f"  size        {r['size_mb']} MB ({r['size_bytes']} bytes)")
    if "duration_s" in r:
        print(f"  duration    {r['duration_s']} s   container {r.get('container')}   "
              f"bitrate {r.get('overall_bitrate_mbps')} Mb/s")
    v = r.get("video")
    if v:
        print(f"  video       {v['codec']} {v['profile'] or ''}  {v['display_size']} ({v['orientation']}, "
              f"rotation {v['rotation_deg']})  {v['fps']} fps{' VFR' if v['variable_frame_rate'] else ''}")
        print(f"  colour      {v['pix_fmt']} {v['bit_depth']}-bit  {v['hdr']}  "
              f"(transfer {v['color_transfer']}, primaries {v['color_primaries']})")
    a = r.get("audio")
    if a:
        print(f"  audio       {a['codec']} {a['sample_rate']} Hz {a['channels']} ch ({a['layout']})")
    if "faststart" in r:
        print(f"  faststart   {r['faststart']}")
    if "decode_ok" in r:
        print(f"  decode      {'OK' if r['decode_ok'] else 'ERRORS'} ({r['decode_test']})")
    for w in r["warnings"]:
        print(f"  note        {w}")
    for p in r["problems"]:
        print(f"  PROBLEM     {p}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--full-decode", action="store_true", help="decode the whole file, not just 10 s")
    ap.add_argument("--expect-bytes", type=int, help="expected file size, e.g. from Drive metadata")
    ap.add_argument("--json", help="write the reports to this JSON file")
    args = ap.parse_args()

    reports = [check(f, args.full_decode, args.expect_bytes) for f in args.files]
    for r in reports:
        print_human(r)
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(reports, fh, indent=2)
    sys.exit(0 if all(r["ok"] for r in reports) else 1)


if __name__ == "__main__":
    main()
