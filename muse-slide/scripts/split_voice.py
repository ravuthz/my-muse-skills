#!/usr/bin/env python3
"""Turn a user's own voice-over into one chunk per 10-second scene (<out>/chunks/NNN.wav).

  python3 split_voice.py narration.mp3 --out voice            # one long track: split at pauses
  python3 split_voice.py s01.m4a s02.m4a s03.m4a --out voice  # one file per scene, in this order

One file: silences are detected (--noise dB, --min-silence s) and the track is cut at the
middle of a pause, greedily packing speech into chunks no longer than --max seconds
(default 9.6, so every scene keeps a little air). Several files: each becomes one scene.
Every chunk is converted to 44.1 kHz mono WAV and measured; any chunk over --max is reported
and the exit code is 1 (shorten or re-record that part, or split it by hand).
Writes <out>/chunks/NNN.wav and <out>/split.json {NNN: {source, start, end, secs}}.
"""
import argparse, json, os, re, subprocess, sys

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
ap.add_argument("audio", nargs="+")
ap.add_argument("--out", default="voice")
ap.add_argument("--max", type=float, default=9.6)
ap.add_argument("--noise", default="-35dB")
ap.add_argument("--min-silence", type=float, default=0.25)
a = ap.parse_args()


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def cut(src, dst, start=None, end=None):
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}", "-to", f"{end:.3f}"]
    cmd += ["-i", src, "-af", "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
            "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,areverse",
            "-ar", "44100", "-ac", "1", dst]
    subprocess.run(cmd, check=True)


C = os.path.join(a.out, "chunks")
os.makedirs(C, exist_ok=True)
info, over = {}, []
if len(a.audio) == 1:
    src = a.audio[0]
    total = dur(src)
    r = subprocess.run(["ffmpeg", "-nostats", "-i", src, "-af", f"silencedetect=noise={a.noise}:d={a.min_silence}",
                        "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    pauses = sorted((s + e) / 2 for s, e in zip(starts, ends) if 0.2 < (s + e) / 2 < total - 0.2)
    segs, t0 = [], 0.0
    while total - t0 > 0.3:
        if total - t0 <= a.max:
            segs.append((t0, total)); break
        fits = [p for p in pauses if t0 + 1.0 < p <= t0 + a.max]
        nxt = fits[-1] if fits else next((p for p in pauses if p > t0 + 1.0), total)
        segs.append((t0, nxt)); t0 = nxt
    for i, (s, e) in enumerate(segs, 1):
        dst = os.path.join(C, f"{i:03d}.wav")
        cut(src, dst, s, e)
        info[f"{i:03d}"] = {"source": src, "start": round(s, 3), "end": round(e, 3), "secs": round(dur(dst), 3)}
else:
    for i, src in enumerate(a.audio, 1):
        dst = os.path.join(C, f"{i:03d}.wav")
        cut(src, dst)
        info[f"{i:03d}"] = {"source": src, "secs": round(dur(dst), 3)}
for k, v in info.items():
    flag = "  OVER" if v["secs"] > a.max else ""
    if flag:
        over.append(k)
    print(f"chunk {k}: {v['secs']:.2f}s" + (f"  ({v['start']:.2f}-{v['end']:.2f}s)" if "start" in v else "") + flag)
json.dump(info, open(os.path.join(a.out, "split.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(info)} scene chunk(s) in {C}")
if over:
    print(f"chunks over {a.max}s (no pause to cut at, or the file is too long): {', '.join(over)}")
    sys.exit(1)
