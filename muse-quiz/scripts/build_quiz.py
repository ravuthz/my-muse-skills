#!/usr/bin/env python3
"""Quiz builder v4 — driven by config.json with cute animated background & picture animations.

Structure:
  HOOK (config.hook_seconds): cute animated pastel background, welcome text +
        title + the 3 config welcome.images (cover-cropped to the SAME aspect
        ratio as rounded cards with a drop shadow and NO white background/frame,
        with gentle staggered float + pop-in).
  Per animal:
    GUESS (config.guess_seconds = 3s): cute animated background, bouncy pop-in
        + gentle float/tilt animal photo card + bouncing '?' badge, every_scene
        title, number and level at their config positions, animated loading bar
        with moving sparkle glint filling over guess_seconds.
    ANSWER, per language in narration.order (english, khmer, chinese):
        PREVIEW stage (answer.preview_seconds = 2s): that language's name
          appears on the one-line banner (earlier segments stay, white) while
          the cute background continues gently animating.
        SPEAKING stage (length of the /my-voice chunk): the spoken segment is
          highlighted (yellow, dark pill background, pulsing size) while its
          narration plays. Voices: english.mp3 for English and Chinese,
          khmer.mp3 for Khmer (chunks in narration/{en,kh,zh}, made by
          narrate.py with /my-voice, or edge-tts when /my-voice is absent).
    SETTLE 0.5s with all three segments white.
  END card 3s on cute animated background. Music bed low + dings, mastered to
  ~-14 LUFS by iterated fixed-gain + limiter passes.
"""
import json, math, os, re, struct, subprocess, sys, tempfile, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter
try:
    import frames_base as v1
except ImportError:
    import make_animal_quiz as v1

BASE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(BASE, "config.json")))
NAMES = {a["id"]: a for a in json.load(open(os.path.join(v1.ANIMALS_DIR, "names.json")))}
W, H = v1.W, v1.H
ORDER = CFG["narration"]["order"]                     # english, khmer, chinese
LINEKEY = {"english": "english", "khmer": "khmer", "chinese": "chinese"}
FONTKEY = {"english": "latin", "khmer": "khmer", "chinese": "chinese"}
BG_CFG = CFG.get("background", {"style": "cute_pastel"})
ANIM_CFG = CFG.get("question_animation", {"style": "pop_wiggle"})


def C(hexcol):
    hexcol = hexcol.lstrip("#")
    return tuple(int(hexcol[i:i + 2], 16) for i in (0, 2, 4))


def spec_font(spec, scale=1.0):
    path = spec.get("file") or spec.get("font_file")
    size = spec.get("size") or spec.get("font_size")
    family = spec.get("family") or spec.get("font_name") or ""
    kw = {}
    if path.endswith(".ttc"):
        kw["index"] = 0
    if "Khmer" in family:
        kw["raqm"] = True
    return v1.font(path, max(10, int(size * scale)), **kw)


def dur(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


# ---------------- narration cleanup (my-voice §3, with fallbacks) ----------------
def clean_chunks():
    out = {}
    for lang, folder in CFG["narration"]["dirs"].items():
        clean_dir = os.path.join(BASE, folder, "clean")
        os.makedirs(clean_dir, exist_ok=True)
        out[lang] = []
        for i in range(1, len(CFG["animals"]) + 1):
            src = os.path.join(BASE, folder, "chunks", f"{i:03d}.wav")
            t = os.path.join(clean_dir, f"{i:03d}_t.wav")
            n = os.path.join(clean_dir, f"{i:03d}.wav")
            v1.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    "highpass=f=70,lowpass=f=12000,afftdn=nr=8:nf=-45:tn=1,"
                    "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
                    "areverse,silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
                    "areverse", "-ar", "44100", "-ac", "1", t])

            def measure(p):
                rr = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128",
                                     "-f", "null", "-"], capture_output=True, text=True)
                mm = re.findall(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+)", rr.stderr)
                return float(mm[-1]) if mm else -70.0

            # cut a long internal silence (TTS pause + tail artifact)
            r = subprocess.run(["ffmpeg", "-nostats", "-i", t, "-af",
                                "silencedetect=noise=-45dB:d=0.15",
                                "-f", "null", "-"], capture_output=True, text=True)
            starts = re.findall(r"silence_start: ([\d.]+)", r.stderr)
            ends = re.findall(r"silence_end: ([\d.]+) \| silence_duration: ([\d.]+)", r.stderr)
            for s, (e, d) in zip(starts, ends):
                if float(d) > 0.7 and float(s) > 0.2:
                    cut = float(s) + 0.05
                    cutf = t + ".cut.wav"
                    v1.run(["ffmpeg", "-v", "error", "-y", "-i", t, "-af",
                            f"atrim=0:{cut:.3f},afade=t=out:st={max(0, cut - 0.06):.3f}:d=0.06",
                            "-ar", "44100", "-ac", "1", cutf])
                    os.replace(cutf, t)
                    print(f"  cut internal silence in {lang} {i:03d} at {cut:.2f}s")
                    break
            I = measure(t)
            if I < -35.0:
                print(f"  clean fallback for {lang} {i:03d} (trimmed I={I:.1f})")
                v1.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                        "highpass=f=70,lowpass=f=12000",
                        "-ar", "44100", "-ac", "1", t])
                I = measure(t)
            g = max(-30.0, min(30.0, -18.0 - I))
            tempo = float(CFG.get("narration", {}).get("tempo", 1.0))
            af = f"volume={g:.2f}dB,alimiter=limit=0.89:level=false"
            if abs(tempo - 1.0) > 0.001:
                af = f"atempo={tempo:.3f}," + af
            v1.run(["ffmpeg", "-v", "error", "-y", "-i", t, "-af", af,
                    "-ar", "44100", "-ac", "1", n])
            out[lang].append(n)
            print(f"clean {lang} {i:03d}: {dur(n):.2f}s (gain {g:+.1f} dB)")
    return out


# ---------------- frames ----------------
def top_bar(img, idx, total, level, show_title=True):
    es = CFG["every_scene"]
    fnt = spec_font(es)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 0, W, 92], fill=(24, 48, 78, 200))
    if es["level"] != "none":
        x = 40 if es["level"] == "top-left" else None
        if x is not None:
            d.text((x, 20), level, font=fnt, fill=C(es["color"]))
    if show_title:
        s = es["title"]
        bb = d.textbbox((0, 0), s, font=fnt)
        d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 16), s, font=fnt, fill=C(es["color"]))
    if es["number"] != "none" and es["number"] == "top-right":
        s = f"{idx} / {total}"
        bb = d.textbbox((0, 0), s, font=fnt)
        d.text((W - 40 - (bb[2] - bb[0]), 18), s, font=fnt, fill=C(es["number_color"]))
    return img


def rounded_card(photo_path, w, h, radius=36):
    """Cover-crop to exactly w x h (same aspect for every card),
    rounded corners, NO white background/frame."""
    img = v1.cover(Image.open(photo_path).convert("RGB"), w, h)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def hook_card(t=0.0):
    if BG_CFG.get("style", "cute_pastel") == "dark_blur":
        img = Image.new("RGB", (W, H), (11, 42, 74))
        d = ImageDraw.Draw(img)
        for i in range(H):
            u = i / H
            d.line([(0, i), (W, i)], fill=(int(11 + 18 * u), int(42 + 46 * u), int(74 + 58 * u)))
        stroke = 0
        sub_col = (200, 220, 240)
    else:
        img = v1.cute_background(t=t, bg_cfg=BG_CFG)
        d = ImageDraw.Draw(img)
        stroke = 6
        sub_col = (36, 68, 102)

    ws, ts = CFG["welcome"], CFG["title"]
    v1.text_center(d, 70, ws["text"], spec_font(ws), C(ws["color"]),
                   stroke=stroke, stroke_fill=(31, 58, 92))
    title = ts["text"].replace("{number}", str(CFG["number"]))
    v1.text_center(d, 215, title, spec_font(ts), C(ts["color"]),
                   stroke=stroke, stroke_fill=(31, 58, 92))

    # 3 images: SAME aspect ratio for all, rounded card + shadow, NO white frame
    card_w, card_h, gap, y0 = 560, 440, 40, 440
    x0 = (W - (card_w * 3 + gap * 2)) // 2
    for k, aid in enumerate(ws["images"]):
        a = NAMES[aid]
        x = x0 + k * (card_w + gap)
        # Gentle staggered pop-in + bob
        lt = max(0.0, t - k * 0.14)
        sc = v1.ease_out_back(min(1.0, lt / 0.40), overshoot=1.7) if lt < 0.40 else 1.0
        bob = int(round(math.sin(t * 2.6 + k * 1.4) * 10))
        cw = max(40, int(round(card_w * sc)))
        ch = max(40, int(round(card_h * sc)))
        cx = x + (card_w - cw) // 2
        cy = y0 + (card_h - ch) // 2 + bob

        shadow = Image.new("RGBA", (cw + 60, ch + 60), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
        sd.rounded_rectangle([30, 38, 30 + cw, 38 + ch], radius=36,
                             fill=(25, 50, 80, 120))
        shadow = shadow.filter(ImageFilter.GaussianBlur(16))
        img.paste(shadow, (cx - 30, cy - 30), shadow)
        card = rounded_card(os.path.join(v1.ANIMALS_DIR, a["file"]), cw, ch)
        img.paste(card, (cx, cy), card)
    v1.text_center(d, 955, "Look  •  Think  •  Shout it out!",
                   v1.font(v1.F_LATIN, 44), sub_col)
    return img


def guess_frame(animal, idx, total, level, t=0.0, local_t=0.0, progress=0.0):
    img = v1.photo_frame(os.path.join(v1.ANIMALS_DIR, animal["file"]),
                         t=t, bg_cfg=BG_CFG, anim_cfg=ANIM_CFG,
                         local_t=local_t, is_question=True)
    top_bar(img, idx, total, level)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 926, W, H], fill=(24, 48, 78, 210))
    v1.mixed_center(d, 938, [
        ("Guess the animal!", v1.font(v1.F_LATIN, 44)),
        ("  •  ", v1.font(v1.F_LATIN, 44)),
        ("ទាយមើល!", v1.font(v1.F_KHMER, 44, raqm=True)),
        ("  •  ", v1.font(v1.F_LATIN, 44)),
        ("猜猜看！", v1.font(v1.F_CJK, 44, index=0)),
    ], (255, 255, 255))
    # Loading bar track + animated fill + sparkle glint at tip
    d.rounded_rectangle([360, 1008, 1560, 1046], radius=19, fill=(65, 86, 114, 230))
    wfill = max(38, int(round(1200 * max(0.0, min(1.0, progress)))))
    d.rounded_rectangle([360, 1008, 360 + wfill, 1046], radius=19, fill=(255, 193, 37, 255))
    # glossy highlight strip along top of bar
    if wfill > 48:
        d.rounded_rectangle([372, 1014, 360 + wfill - 12, 1024], radius=5, fill=(255, 232, 138, 190))
    # sparkle dot at the leading edge
    tip_x = 360 + wfill - 14
    v1._draw_sparkle(d, tip_x, 1027, 13 + 3 * math.sin(local_t * 10.0), (255, 255, 255, 235))
    return img


def answer_frame(animal, idx, total, level, shown, highlight=None, pulse=1.0, t=0.0):
    """ONE-LINE answer (config answer.layout = "one_line"): all shown
    language names sit side by side on a single line, separated by " • "."""
    img = v1.photo_frame(os.path.join(v1.ANIMALS_DIR, animal["file"]),
                         t=t, bg_cfg=BG_CFG, anim_cfg=ANIM_CFG,
                         local_t=None, is_question=False)
    top_bar(img, idx, total, level, show_title=False)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([0, 900, W, H], fill=(27, 140, 60, 238))
    d.rectangle([0, 900, W, 908], fill=(255, 193, 37))
    ans = CFG["answer"]
    sep = "  •  "
    segs = []
    for j, lang in enumerate(ORDER):
        if j >= shown:
            continue
        spec = ans["fonts"][FONTKEY[lang]]
        is_hi = (highlight == j)
        fnt = spec_font(spec, scale=pulse if is_hi else 1.0)
        text = animal[LINEKEY[lang]]
        bb = d.textbbox((0, 0), text, font=fnt)
        segs.append((j, text, fnt, bb, bb[2] - bb[0], is_hi))
    sep_fnt = spec_font(ans["fonts"]["latin"])
    sep_bb = d.textbbox((0, 0), sep, font=sep_fnt)
    sep_w = sep_bb[2] - sep_bb[0]
    total_w = sum(s[4] for s in segs) + sep_w * max(0, len(segs) - 1)
    if total_w > 1760 and segs:
        shrink = 1760 / total_w
        segs = []
        for j, lang in enumerate(ORDER):
            if j >= shown:
                continue
            spec = dict(ans["fonts"][FONTKEY[lang]])
            spec["size"] = spec.get("size") or spec.get("font_size")
            spec["size"] = int(spec["size"] * shrink)
            is_hi = (highlight == j)
            fnt = spec_font(spec, scale=pulse if is_hi else 1.0)
            text = animal[LINEKEY[lang]]
            bb = d.textbbox((0, 0), text, font=fnt)
            segs.append((j, text, fnt, bb, bb[2] - bb[0], is_hi))
        total_w = sum(s[4] for s in segs) + sep_w * shrink * max(0, len(segs) - 1)
        sep_w = int(sep_w * shrink)
    x = (W - total_w) / 2
    y = 940
    for k, (j, text, fnt, bb, tw, is_hi) in enumerate(segs):
        if k > 0:
            d.text((x - sep_bb[0], y + 8), sep, font=sep_fnt, fill=(255, 255, 255))
            x += sep_w
        col = C(ans["highlight_color"]) if is_hi else C(ans["color"])
        if is_hi:
            d.rounded_rectangle([x + bb[0] - 30, y + bb[1] - 8,
                                 x + bb[0] + tw + 30, y + bb[1] + (bb[3] - bb[1]) + 12],
                                radius=24, fill=(0, 0, 0, 120))
        d.text((x - bb[0], y), text, font=fnt, fill=col)
        x += tw
    return img


def main():
    out_path = os.path.join(BASE, "exports", "Guess-100-Animals-SAMPLE-v5.mp4")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    animals = [NAMES[i] for i in CFG["animals"]]
    n = len(animals)
    levels = CFG["levels"]
    chunks = clean_chunks()
    preview_s = float(CFG["answer"]["preview_seconds"])
    guess_s = float(CFG["guess_seconds"])
    hook_s = float(CFG["hook_seconds"])
    end_s = 3.0

    tmp_root = os.path.join(BASE, ".buildtmp")
    os.makedirs(tmp_root, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="quiz_v4_", dir=tmp_root)
    segs = []
    clock = [0.0]
    placements = []
    reveal_starts = []

    def seq_seg(name, frames, fps, exact_t=None):
        for k, fr in enumerate(frames):
            fr.save(os.path.join(tmp, f"{name}_{k:03d}.png"))
        out = os.path.join(tmp, name + ".mp4")
        vf = "fps=30,format=yuv420p"
        if exact_t:
            vf = "fps=30,tpad=stop_mode=clone:stop_duration=2,format=yuv420p"
        cmd = ["ffmpeg", "-y", "-framerate", str(fps), "-i",
               os.path.join(tmp, f"{name}_%03d.png"),
               "-vf", vf, "-c:v", "libx264",
               "-preset", "medium", "-crf", "20", "-an"]
        if exact_t:
            cmd += ["-t", f"{exact_t:.3f}"]
        cmd += [out]
        v1.run(cmd)
        segs.append(out)

    # HOOK (10 fps animated cute background + gentle bobbing cards)
    hook_steps = max(4, int(round(hook_s * 10)))
    seq_seg("hook", [hook_card(t=k / 10.0) for k in range(hook_steps)], 10, exact_t=hook_s)
    clock[0] += hook_s

    for i, a in enumerate(animals):
        # GUESS (10 fps: animated cute bg + pop-in/wiggle photo + bouncing '?' + loading bar)
        steps = max(4, int(round(guess_s * 10)))
        frames = []
        for k in range(steps):
            lt = k / 10.0
            frames.append(guess_frame(a, i + 1, n, levels[i],
                                      t=clock[0] + lt, local_t=lt,
                                      progress=(k + 1) / steps))
        seq_seg(f"g{i:02d}", frames, 10, exact_t=guess_s)
        clock[0] += guess_s
        reveal_starts.append(clock[0])

        # ANSWER stages per language (6 fps keeps cute bg flowing smoothly)
        for j, lang in enumerate(ORDER):
            p_steps = max(3, int(round(preview_s * 6)))
            p_frames = [answer_frame(a, i + 1, n, levels[i], shown=j + 1,
                                     t=clock[0] + k / 6.0) for k in range(p_steps)]
            seq_seg(f"a{i:02d}p{j}", p_frames, 6, exact_t=preview_s)
            clock[0] += preview_s

            f = chunks[lang][i]
            sd = dur(f)
            placements.append((f, clock[0]))
            s_steps = max(3, int(sd * 6))
            s_frames = []
            for k in range(s_steps):
                pulse = 1.0 + 0.07 * math.sin(2 * math.pi * k / max(3, s_steps - 1))
                s_frames.append(answer_frame(a, i + 1, n, levels[i], shown=j + 1,
                                             highlight=j, pulse=pulse,
                                             t=clock[0] + k / 6.0))
            seq_seg(f"a{i:02d}s{j}", s_frames, 6, exact_t=sd)
            clock[0] += sd

        z_frames = [answer_frame(a, i + 1, n, levels[i], shown=3,
                                 t=clock[0] + k / 6.0) for k in range(3)]
        seq_seg(f"a{i:02d}z", z_frames, 6, exact_t=0.5)
        clock[0] += 0.5

    end_steps = max(4, int(round(end_s * 10)))
    seq_seg("end", [v1.end_card(t=clock[0] + k / 10.0, bg_cfg=BG_CFG)
                    for k in range(end_steps)], 10, exact_t=end_s)
    total = clock[0] + end_s
    print(f"total {total:.1f}s; reveals at {[round(x, 1) for x in reveal_starts]}")

    concat = os.path.join(tmp, "concat.txt")
    with open(concat, "w") as fh:
        for s in segs:
            fh.write(f"file '{s}'\n")
    video_only = os.path.join(tmp, "video.mp4")
    v1.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat,
            "-c", "copy", video_only])

    lv = CFG.get("audio", {})
    vol_music = float(lv.get("background_music", 0.12))
    vol_voice = float(lv.get("narration", 1.00))
    vol_sfx = float(lv.get("sound_effect", 0.40))
    duck = float(lv.get("duck_during_speech", 0.22))
    print(f"audio levels: music {vol_music:.0%} (duck {duck:.0%} on speech), narration {vol_voice:.0%}, sfx {vol_sfx:.0%}")
    music = os.path.join(tmp, "music.wav")
    v1.make_audio(music, total, [])
    if 0.0 <= duck < 0.999 and placements:
        with wave.open(music, "rb") as wf:
            sr = wf.getframerate()
            raw_b = wf.readframes(wf.getnframes())
        samps = list(struct.unpack(f"<{len(raw_b)//2}h", raw_b))
        env = [1.0] * len(samps)
        fade_in_s, fade_out_s = 0.12, 0.20
        for fpath, t0 in placements:
            t1 = t0 + dur(fpath)
            a, b = max(0, int((t0 - fade_in_s) * sr)), max(0, int(t0 * sr))
            c, d_i = min(len(samps), int(t1 * sr)), min(len(samps), int((t1 + fade_out_s) * sr))
            for k in range(a, b):
                u = (k - a) / max(1, b - a)
                g = 1.0 - (1.0 - duck) * (0.5 - 0.5 * math.cos(math.pi * u))
                if g < env[k]: env[k] = g
            for k in range(b, c):
                if duck < env[k]: env[k] = duck
            for k in range(c, d_i):
                u = (k - c) / max(1, d_i - c)
                g = duck + (1.0 - duck) * (0.5 - 0.5 * math.cos(math.pi * u))
                if g < env[k]: env[k] = g
        with wave.open(music, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(b"".join(struct.pack("<h", int(round(s * e))) for s, e in zip(samps, env)))
    dings = os.path.join(tmp, "dings.wav")
    out = [0.0] * int(total * v1.SR)
    for rt in reveal_starts:
        v1.pluck(880.0, rt, 0.7, 0.55, out)
        v1.pluck(1318.51, rt, 0.7, 0.33, out)
    peak = max(abs(x) for x in out) or 1.0
    with wave.open(dings, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(v1.SR)
        wf.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767,
                       int(x * (0.85 / peak) * 32767)))) for x in out))
    cmd = ["ffmpeg", "-y", "-i", music, "-i", dings]
    for f, _ in placements:
        cmd += ["-i", f]
    fc = [f"[0:a]volume={vol_music:.2f}[m]", f"[1:a]volume={vol_sfx:.2f}[s]"]
    labels = ["[m]", "[s]"]
    for k, (_, start) in enumerate(placements, 1):
        ms = int(start * 1000)
        fc.append(f"[{k + 1}:a]volume={vol_voice:.2f},adelay={ms}|{ms}[v{k}]")
        labels.append(f"[v{k}]")
    fc.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[a]")
    mix = os.path.join(tmp, "mix.wav")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[a]",
            "-ar", "44100", "-ac", "1", mix]
    v1.run(cmd)

    raw = os.path.join(tmp, "raw.mp4")
    v1.run(["ffmpeg", "-y", "-i", video_only, "-i", mix, "-map", "0:v",
            "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", raw])
    m = v1.loudnorm_measure(raw)
    gain = -14.0 - float(m["input_i"])
    v1.run(["ffmpeg", "-y", "-i", raw, "-af",
            f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false:attack=5:release=50",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", out_path])
    for attempt in range(4):
        final = v1.loudnorm_measure(out_path)
        diff = -14.0 - float(final["input_i"])
        print(f"master pass {attempt}: I={final['input_i']} TP={final['input_tp']} diff={diff:+.2f}")
        if abs(diff) <= 0.6:
            break
        tmp_out = out_path + ".tmp.mp4"
        v1.run(["ffmpeg", "-y", "-i", out_path, "-af",
                f"volume={diff:.2f}dB,alimiter=limit=0.84:level=false:attack=5:release=50",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", tmp_out])
        os.replace(tmp_out, out_path)
    print("Wrote", out_path)


if __name__ == "__main__":
    main()
