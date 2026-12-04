#!/usr/bin/env python3
"""Voice every line of <dir>/lines.txt: /my-voice when installed, edge-tts when it is not.

  python3 narrate.py --dir voice --lang english            # auto: /my-voice if found, else edge-tts
  python3 narrate.py --dir narration/zh --lang chinese
  python3 narrate.py --dir voice --engine edge --voice en-US-AndrewMultilingualNeural --rate -5%
  python3 narrate.py --dir voice --engine my-voice -- --slow 0.95   # args after -- go to my-voice tts_batch.py

Both engines write the same layout, so the rest of a skill does not care which one ran:
  <dir>/lines.txt        one spoken line per row; rows starting with "#" are skipped
  <dir>/chunks/NNN.txt   the text of line NNN       <dir>/chunks/NNN.wav   its voice-over (44.1 kHz mono)
  <dir>/tts_log.json     {NNN: {service, secs, ok, text}}
Re-running only voices missing chunks (> 0.3 s); --redo 3,7 voices those lines again; --only 1 voices just line 1.

Engine choice (--engine auto): /my-voice is used when its tts_batch.py is found at $MY_VOICE_DIR,
~/.agents/skills/my-voice or a sibling ../my-voice of this skill; otherwise edge-tts (free Microsoft
neural voices; needs network and `pip3 install edge-tts`). --lang chinese runs /my-voice with
--lang english (the English reference voice reads Chinese, as the muse-quiz rule asks).

Default edge voices (override with --voice or $EDGE_VOICE_<LANG>, e.g. EDGE_VOICE_KHMER=km-KH-PisethNeural):
  english -> en-US-AvaMultilingualNeural   khmer -> km-KH-SreymomNeural   chinese -> zh-CN-XiaoxiaoNeural
Exit code 1 if any line still failed.
"""
import argparse, json, os, re, shutil, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

EDGE_VOICES = {"english": "en-US-AvaMultilingualNeural", "khmer": "km-KH-SreymomNeural",
               "chinese": "zh-CN-XiaoxiaoNeural"}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
ap.add_argument("--dir", required=True)
ap.add_argument("--lang", choices=["auto", "english", "khmer", "chinese"], default="auto",
                help="script language (default: detect Khmer / Chinese / English from lines.txt)")
ap.add_argument("--engine", choices=["auto", "my-voice", "edge"], default="auto")
ap.add_argument("--voice", help="edge-tts voice name (edge engine only)")
ap.add_argument("--rate", default="+0%", help="edge-tts speaking rate, e.g. -5%% (edge engine only)")
ap.add_argument("--jobs", type=int, default=2, help="lines voiced at once (default 2)")
ap.add_argument("--retries", type=int, default=3, help="extra attempts per line (edge engine)")
ap.add_argument("--redo", default="", help="comma-separated line numbers to voice again")
ap.add_argument("--only", default="", help="comma-separated line numbers to voice")
a, extra = ap.parse_known_args()
extra = [x for x in extra if x != "--"]

W = os.path.abspath(a.dir)
lines_path = os.path.join(W, "lines.txt")
if not os.path.exists(lines_path):
    sys.exit(f"no lines.txt in {W}")
lines = [l.strip() for l in open(lines_path, encoding="utf-8") if l.strip() and not l.strip().startswith("#")]
text = "".join(lines)
lang = a.lang
if lang == "auto":
    if any("ក" <= ch <= "៿" for ch in text):
        lang = "khmer"
    elif any("一" <= ch <= "鿿" for ch in text):
        lang = "chinese"
    else:
        lang = "english"


def find_my_voice():
    cands = [os.environ.get("MY_VOICE_DIR", ""), os.path.expanduser("~/.agents/skills/my-voice")]
    for p in (os.path.abspath(__file__), os.path.realpath(__file__)):  # skill/scripts/narrate.py
        cands.append(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(p))), "my-voice"))
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "scripts", "tts_batch.py")):
            return os.path.join(c, "scripts", "tts_batch.py")
    return None


engine, my_voice = a.engine, find_my_voice()
if engine == "auto":
    engine = "my-voice" if my_voice else "edge"
    print(f"engine: {engine}" + (f" ({my_voice})" if my_voice else " (/my-voice not installed)"), flush=True)
elif engine == "my-voice" and not my_voice:
    sys.exit("/my-voice is not installed (no my-voice/scripts/tts_batch.py found); use --engine edge")

if engine == "my-voice":
    cmd = [sys.executable, my_voice, "--dir", W, "--lang", "english" if lang == "chinese" else lang,
           "--jobs", str(a.jobs)]
    for k, v in (("--redo", a.redo), ("--only", a.only)):
        if v:
            cmd += [k, v]
    sys.exit(subprocess.run(cmd + extra).returncode)

# ---------------- edge-tts engine ----------------
if shutil.which("edge-tts"):
    EDGE = ["edge-tts"]
else:
    try:
        import edge_tts  # noqa: F401
        EDGE = [sys.executable, "-m", "edge_tts"]
    except ImportError:
        sys.exit("edge-tts is not installed: pip3 install edge-tts  (or: pipx install edge-tts)")
if not shutil.which("ffmpeg"):
    sys.exit("ffmpeg is required")

voice_name = a.voice or os.environ.get(f"EDGE_VOICE_{lang.upper()}") or EDGE_VOICES[lang]
C = os.path.join(W, "chunks")
os.makedirs(C, exist_ok=True)
nums = lambda s: {int(x) for x in re.split(r"[,\s]+", s) if x.strip()}
redo, only = nums(a.redo), nums(a.only)
log_path = os.path.join(W, "tts_log.json")
log = json.load(open(log_path, encoding="utf-8")) if os.path.exists(log_path) else {}
lock = threading.Lock()
service = f"edge-tts {voice_name}"


def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def voice(n):
    key = f"{n:03d}"
    txt, mp3, wav = (os.path.join(C, f"{key}{ext}") for ext in (".txt", ".edge.mp3", ".wav"))
    open(txt, "w", encoding="utf-8").write(lines[n - 1])
    t0, err = time.time(), ""
    for attempt in range(a.retries + 1):
        if attempt:
            time.sleep(2 * attempt)  # the service closes connections now and then; back off and retry
        r = subprocess.run(EDGE + ["--voice", voice_name, f"--rate={a.rate}", "--file", txt,
                                   "--write-media", mp3], capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(mp3):
            c = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp3, "-ar", "44100", "-ac", "1", wav],
                               capture_output=True, text=True)
            os.remove(mp3)
            if c.returncode == 0 and dur(wav) > 0.3:
                with lock:
                    log[key] = {"service": service, "secs": round(time.time() - t0, 1), "ok": True,
                                "text": lines[n - 1]}
                return n, True, service
            err = (c.stderr.strip().splitlines() or ["empty audio"])[-1]
        else:
            err = (r.stderr.strip().splitlines() or ["no output"])[-1]
    with lock:
        log[key] = {"service": None, "secs": round(time.time() - t0, 1), "ok": False, "error": err,
                    "text": lines[n - 1]}
    return n, False, err


todo = [n for n in range(1, len(lines) + 1)
        if (not only or n in only)
        and (n in redo or not (os.path.exists(os.path.join(C, f"{n:03d}.wav")) and dur(os.path.join(C, f"{n:03d}.wav")) > 0.3))]
print(f"{len(lines)} spoken lines ({lang}, {service}), {len(todo)} to voice with {a.jobs} job(s)"
      + (f", {len(lines) - len(todo)} already done" if len(lines) > len(todo) else ""), flush=True)
t0, done, failed = time.time(), 0, []
with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
    for fut in as_completed([ex.submit(voice, n) for n in todo]):
        n, ok, info = fut.result()
        done += 1
        if not ok:
            failed.append(n)
        print(f"  [{done}/{len(todo)}] line {n:03d} {'ok via ' + info if ok else 'FAILED: ' + info}", flush=True)
        with lock:
            json.dump(log, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"done in {int(time.time() - t0)}s; service: {service}")
if failed:
    print(f"FAILED lines (re-run the same command to retry only these): {', '.join(map(str, sorted(failed)))}")
    sys.exit(1)
