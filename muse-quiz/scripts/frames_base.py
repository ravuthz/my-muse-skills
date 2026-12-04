#!/usr/bin/env python3
"""Shared drawing, cute animated background, and audio helpers for Muse Quiz.

Format: 1920x1080, 30fps, H.264+AAC, ~-14 LUFS.
Khmer is rendered as ONE string with Pillow's RAQM layout engine
(NotoSansKhmer) -- never split per character.
"""
import argparse, json, math, os, re, struct, subprocess, sys, tempfile, wave
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
ANIMALS_DIR = os.path.join(BASE, "assets", "animals")
W, H, FPS = 1920, 1080, 30

F_KHMER = "/usr/share/fonts/truetype/noto/NotoSansKhmer-Bold.ttf"
F_KHMER_R = "/usr/share/fonts/truetype/noto/NotoSansKhmer-Regular.ttf"
F_CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
F_LATIN = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
F_LATIN_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path, size, index=None, raqm=False):
    kw = {}
    if index is not None:
        kw["index"] = index
    if raqm:
        kw["layout_engine"] = ImageFont.Layout.RAQM
    return ImageFont.truetype(path, size, **kw)


def parse_ids(spec):
    ids = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            ids.extend(range(int(a), int(b) + 1))
        elif part:
            ids.append(int(part))
    return ids


def hex_rgb(hexcol):
    hexcol = hexcol.lstrip("#")
    return tuple(int(hexcol[i:i + 2], 16) for i in (0, 2, 4))


def ease_out_back(u, overshoot=1.70158):
    u = max(0.0, min(1.0, u))
    c3 = overshoot + 1.0
    return 1.0 + c3 * ((u - 1.0) ** 3) + overshoot * ((u - 1.0) ** 2)


def text_center(draw, y, s, fnt, fill, stroke=0, stroke_fill=(0, 0, 0)):
    bbox = draw.textbbox((0, 0), s, font=fnt)
    w = bbox[2] - bbox[0]
    draw.text(((W - w) / 2 - bbox[0], y), s, font=fnt, fill=fill,
              stroke_width=stroke, stroke_fill=stroke_fill)
    return bbox[3] - bbox[1]


def mixed_center(draw, y, segments, fill):
    """Draw a line made of several scripts, each in its own font."""
    widths = []
    total = 0
    for s, fnt in segments:
        bbox = draw.textbbox((0, 0), s, font=fnt)
        w = bbox[2] - bbox[0]
        widths.append((s, fnt, bbox, w))
        total += w
    x = (W - total) / 2
    max_h = 0
    for s, fnt, bbox, w in widths:
        draw.text((x - bbox[0], y), s, font=fnt, fill=fill)
        x += w
        max_h = max(max_h, bbox[3] - bbox[1])
    return max_h


def cover(img, w, h):
    """Scale + centre-crop to cover w x h (no stretching)."""
    iw, ih = img.size
    s = max(w / iw, h / ih)
    img = img.resize((round(iw * s), round(ih * s)), Image.LANCZOS)
    x = (img.width - w) // 2
    y = (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def fit(img, w, h):
    """Scale to fit inside w x h, preserving aspect ratio."""
    iw, ih = img.size
    s = min(w / iw, h / ih)
    return img.resize((round(iw * s), round(ih * s)), Image.LANCZOS)


# ---------------- cute animated background ----------------
_GRAD_CACHE = {}


def _pastel_gradient(palette):
    key = tuple(palette)
    if key in _GRAD_CACHE:
        return _GRAD_CACHE[key].copy()
    c0, c1, c2 = [hex_rgb(c) for c in palette[:3]]
    strip = Image.new("RGB", (1, H))
    px = strip.load()
    for y in range(H):
        u = y / (H - 1)
        if u < 0.55:
            k = u / 0.55
            col = tuple(int(c0[i] + (c1[i] - c0[i]) * k) for i in range(3))
        else:
            k = (u - 0.55) / 0.45
            col = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
        px[0, y] = col
    grad = strip.resize((W, H), Image.BILINEAR)
    _GRAD_CACHE[key] = grad
    return grad.copy()


def _draw_cloud(d, cx, cy, scale, alpha=210):
    r = int(42 * scale)
    col = (255, 255, 255, alpha)
    sh = (180, 215, 240, int(alpha * 0.45))
    # soft bottom tint
    d.rounded_rectangle([cx - int(r * 2.1), cy - int(r * 0.15),
                         cx + int(r * 2.1), cy + int(r * 0.95)],
                        radius=int(r * 0.5), fill=sh)
    # fluffy puffs
    for dx, dy, rad in [(-1.25, 0.15, 0.85), (-0.45, -0.35, 1.05),
                        (0.45, -0.25, 0.95), (1.25, 0.18, 0.80)]:
        px, py, pr = cx + int(dx * r), cy + int(dy * r), int(rad * r)
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=col)
    d.rounded_rectangle([cx - int(r * 2.05), cy - int(r * 0.25),
                         cx + int(r * 2.05), cy + int(r * 0.82)],
                        radius=int(r * 0.5), fill=col)


def _draw_sparkle(d, cx, cy, size, col):
    if size < 2:
        return
    r1 = size
    r2 = max(2, size * 0.30)
    pts = [
        (cx, cy - r1), (cx + r2, cy - r2),
        (cx + r1, cy), (cx + r2, cy + r2),
        (cx, cy + r1), (cx - r2, cy + r2),
        (cx - r1, cy), (cx - r2, cy - r2),
    ]
    d.polygon(pts, fill=col)


def _draw_paw(d, cx, cy, size, angle_rad, col):
    def rot(x, y):
        ca, sa = math.cos(angle_rad), math.sin(angle_rad)
        return cx + x * ca - y * sa, cy + x * sa + y * ca

    # main pad
    px, py = rot(0, size * 0.22)
    r = size * 0.38
    d.ellipse([px - r, py - r * 0.85, px + r, py + r * 0.85], fill=col)
    # 4 toes
    for tx, ty in [(-0.55, -0.25), (-0.20, -0.52), (0.20, -0.52), (0.55, -0.25)]:
        bx, by = rot(tx * size, ty * size)
        tr = size * 0.19
        d.ellipse([bx - tr, by - tr, bx + tr, by + tr], fill=col)


def cute_background(t=0.0, bg_cfg=None):
    """Render a cheerful pastel animated background at time `t` (seconds)."""
    bg_cfg = bg_cfg or {}
    palette = bg_cfg.get("palette") or ["#8BD3FF", "#DDF6EA", "#FFF4C8"]
    elements = set(bg_cfg.get("elements") or ["clouds", "sparkles", "paws", "bubbles"])
    img = _pastel_gradient(palette).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")

    # Soft rolling pastel hills along the bottom
    sway = math.sin(t * 0.7) * 14
    d.ellipse([-260 + sway, H - 290, 1180 + sway, H + 340], fill=(176, 232, 186, 170))
    d.ellipse([760 - sway, H - 310, W + 320 - sway, H + 360], fill=(154, 222, 174, 185))

    # Floating translucent bubbles
    if "bubbles" in elements:
        bubbles = [
            (180, 920, 44, 26, 0.0), (460, 740, 28, 34, 1.3),
            (1520, 860, 52, 22, 2.1), (1760, 620, 32, 30, 0.7),
            (290, 460, 22, 28, 3.4), (1650, 340, 26, 24, 4.2),
        ]
        for bx0, by0, br, spd, ph in bubbles:
            by = (by0 - t * spd) % (H + 140) - 70
            bx = bx0 + math.sin(t * 1.1 + ph) * 24
            d.ellipse([bx - br, by - br, bx + br, by + br],
                      fill=(255, 255, 255, 65), outline=(255, 255, 255, 130), width=3)
            # tiny specular dot
            sr = max(4, br * 0.22)
            d.ellipse([bx - br * 0.45 - sr, by - br * 0.45 - sr,
                       bx - br * 0.45 + sr, by - br * 0.45 + sr],
                      fill=(255, 255, 255, 150))

    # Drifting fluffy clouds
    if "clouds" in elements:
        clouds = [
            (200, 180, 1.15, 22), (760, 135, 0.85, 15),
            (1360, 210, 1.25, 26), (1820, 150, 0.95, 18),
        ]
        for cx0, cy0, sc, spd in clouds:
            cx = (cx0 + t * spd) % (W + 460) - 230
            cy = cy0 + math.sin(t * 0.9 + cx0 * 0.01) * 7
            _draw_cloud(d, cx, cy, sc, alpha=215)

    # Floating cute paw prints
    if "paws" in elements:
        paws = [
            (135, 640, 30, 20, -0.25, (255, 179, 186, 135)),
            (245, 320, 24, 18, 0.22, (255, 204, 128, 135)),
            (1775, 520, 32, 22, 0.28, (255, 179, 186, 135)),
            (1675, 790, 26, 17, -0.20, (186, 200, 255, 145)),
            (160, 860, 22, 16, 0.18, (255, 214, 153, 140)),
        ]
        for px0, py0, sz, spd, ang, col in paws:
            py = (py0 - t * spd) % (H + 120) - 60
            px = px0 + math.sin(t * 1.2 + px0 * 0.02) * 18
            _draw_paw(d, px, py, sz, ang + math.sin(t * 1.4 + px0) * 0.14, col)

    # Twinkling pastel sparkles
    if "sparkles" in elements:
        sparkles = [
            (120, 250, 20, 2.4, 0.0, (255, 224, 102)),
            (310, 740, 16, 2.9, 1.1, (255, 168, 198)),
            (1610, 260, 22, 2.2, 2.0, (255, 224, 102)),
            (1790, 730, 18, 3.1, 0.6, (255, 255, 255)),
            (220, 520, 14, 2.7, 3.2, (255, 255, 255)),
            (1700, 440, 15, 2.5, 4.1, (255, 168, 198)),
        ]
        for sx, sy, s_max, freq, ph, rgb in sparkles:
            pulse = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * freq + ph))
            alpha = int(120 + 135 * pulse)
            _draw_sparkle(d, sx, sy, s_max * pulse, (*rgb, alpha))

    return img.convert("RGB")


def photo_frame(photo_path, t=0.0, bg_cfg=None, anim_cfg=None, local_t=None, is_question=False):
    """Compose animal photo over cute animated background (or dark_blur fallback).

    When `is_question=True`, applies bouncy pop-in, gentle float + subtle tilt,
    and an animated bouncing '?' badge on the photo card corner.
    """
    bg_cfg = bg_cfg or {}
    anim_cfg = anim_cfg or {}
    img = Image.open(photo_path).convert("RGB")

    if bg_cfg.get("style", "cute_pastel") == "dark_blur":
        bg = cover(img, W, H).filter(ImageFilter.GaussianBlur(28))
        bg = bg.point(lambda p: int(p * 0.45))
    else:
        bg = cute_background(t=t, bg_cfg=bg_cfg)

    fg = fit(img, 1140, 740)
    pad = 14
    card_w, card_h = fg.width + pad * 2, fg.height + pad * 2

    # Build rounded sticker-style card (white frame + rounded inner photo)
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=34, fill=(255, 255, 255, 255))
    mask = Image.new("L", (fg.width, fg.height), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, fg.width - 1, fg.height - 1], radius=24, fill=255)
    card.paste(fg, (pad, pad), mask)

    # Animation transform for question stage (or subtle settle for answer stage)
    scale = 1.0
    dy = 0.0
    angle = 0.0
    if is_question and anim_cfg.get("style", "pop_wiggle") != "none":
        lt = 0.0 if local_t is None else max(0.0, local_t)
        pop_s = float(anim_cfg.get("pop_in_seconds", 0.35))
        if pop_s > 0 and lt < pop_s:
            u = lt / pop_s
            scale = 0.68 + 0.32 * ease_out_back(u, overshoot=1.9)
        else:
            scale = 1.0 + 0.015 * math.sin(lt * 3.2)
        float_px = float(anim_cfg.get("float_px", 10))
        tilt_deg = float(anim_cfg.get("tilt_deg", 2.0))
        dy = math.sin(lt * 2.8) * float_px
        angle = math.sin(lt * 2.1) * tilt_deg

    if abs(scale - 1.0) > 0.002:
        nw = max(40, int(round(card_w * scale)))
        nh = max(40, int(round(card_h * scale)))
        card = card.resize((nw, nh), Image.LANCZOS)
    if abs(angle) > 0.05:
        card = card.rotate(angle, resample=Image.BICUBIC, expand=True)

    # Soft drop shadow derived from card alpha
    sh_alpha = card.split()[3].point(lambda p: int(p * 0.32))
    shadow = Image.new("RGBA", (card.width + 48, card.height + 48), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", card.size, (32, 58, 86, 255))
    sh_layer.putalpha(sh_alpha)
    shadow.paste(sh_layer, (24, 34))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))

    cx = W // 2
    cy = 498 + int(round(dy))
    bg_rgba = bg.convert("RGBA")
    bg_rgba.paste(shadow, (cx - shadow.width // 2, cy - shadow.height // 2), shadow)
    bg_rgba.paste(card, (cx - card.width // 2, cy - card.height // 2), card)

    # Bouncing cute '?' badge on the top-right corner of the question photo
    if is_question and anim_cfg.get("show_question_badge", True):
        lt = 0.0 if local_t is None else max(0.0, local_t)
        pop_s = float(anim_cfg.get("pop_in_seconds", 0.35))
        b_scale = ease_out_back(min(1.0, lt / max(0.01, pop_s)), overshoot=2.2) if lt < pop_s else (1.0 + 0.07 * math.sin(lt * 5.2))
        b_angle = math.sin(lt * 4.2) * 8.0
        r = int(round(68 * max(0.25, b_scale)))
        badge_sz = r * 2 + 24
        badge = Image.new("RGBA", (badge_sz, badge_sz), (0, 0, 0, 0))
        bd = ImageDraw.Draw(badge)
        c = badge_sz // 2
        bd.ellipse([c - r, c - r, c + r, c + r], fill=(255, 193, 37, 255),
                   outline=(255, 255, 255, 255), width=7)
        qf = font(F_LATIN, max(24, int(round(92 * max(0.25, b_scale)))))
        qb = bd.textbbox((0, 0), "?", font=qf)
        bd.text((c - (qb[2] - qb[0]) / 2 - qb[0], c - (qb[3] - qb[1]) / 2 - qb[1] - 4),
                "?", font=qf, fill=(44, 52, 72, 255))
        badge = badge.rotate(b_angle, resample=Image.BICUBIC, expand=True)
        bx = min(W - badge.width - 24, cx + int(card_w * 0.47) - badge.width // 2)
        by = max(100, cy - int(card_h * 0.45) - badge.height // 2 + int(math.sin(lt * 4.5) * 6))
        bg_rgba.paste(badge, (bx, by), badge)

    return bg_rgba.convert("RGB")


def end_card(t=0.0, bg_cfg=None):
    bg_cfg = bg_cfg or {}
    if bg_cfg.get("style", "cute_pastel") == "dark_blur":
        img = Image.new("RGB", (W, H), (11, 42, 74))
        d = ImageDraw.Draw(img)
        for i in range(H):
            u = i / H
            d.line([(0, i), (W, i)], fill=(int(11 + 18 * u), int(42 + 46 * u), int(74 + 58 * u)))
        text_center(d, 330, "HOW MANY DID YOU GUESS?", font(F_LATIN, 92), (255, 255, 255))
        text_center(d, 480, "តើអ្នកទាយត្រូវប៉ុន្មាន?", font(F_KHMER, 64, raqm=True), (255, 193, 37))
        text_center(d, 590, "你猜对了多少个？", font(F_CJK, 64, index=0), (255, 193, 37))
        text_center(d, 760, "Thanks for playing!", font(F_LATIN_R, 48), (200, 220, 240))
        return img

    img = cute_background(t=t, bg_cfg=bg_cfg).convert("RGBA")
    d = ImageDraw.Draw(img, "RGBA")
    bob = int(round(math.sin(t * 2.8) * 8))
    # Soft white floating card for crisp contrast on pastel sky
    d.rounded_rectangle([240, 240 + bob, W - 240, 860 + bob], radius=48,
                        fill=(255, 255, 255, 225), outline=(255, 255, 255, 255), width=6)
    text_center(d, 315 + bob, "HOW MANY DID YOU GUESS?",
                font(F_LATIN, 86), (31, 64, 104))
    text_center(d, 465 + bob, "តើអ្នកទាយត្រូវប៉ុន្មាន?",
                font(F_KHMER, 64, raqm=True), (230, 126, 34))
    text_center(d, 580 + bob, "你猜对了多少个？",
                font(F_CJK, 64, index=0), (46, 158, 92))
    text_center(d, 730 + bob, "Thanks for playing!",
                font(F_LATIN_R, 46), (86, 110, 138))
    return img.convert("RGB")


# ---------------- audio ----------------
SR = 44100
PENTA = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50, 1174.66, 1318.51]


def pluck(freq, t0, dur, vol, out):
    n0 = int(t0 * SR)
    n = int(dur * SR)
    for i in range(n):
        if n0 + i >= len(out):
            break
        t = i / SR
        env = math.exp(-t * 6.0)
        out[n0 + i] += vol * env * (math.sin(2 * math.pi * freq * t)
                                    + 0.35 * math.sin(2 * math.pi * freq * 2 * t))


def make_audio(path, total_dur, reveal_times):
    out = [0.0] * int(total_dur * SR)
    beat = 0.5  # 120 BPM
    seq = [0, 2, 4, 7, 5, 4, 2, 1, 0, 4, 7, 5, 4, 2, 0, 7]
    step = 0
    t = 0.0
    while t < total_dur - 0.4:
        pluck(PENTA[seq[step % len(seq)] % len(PENTA)], t, 0.45, 0.16, out)
        step += 1
        t += beat
    for rt in reveal_times:  # ding at each reveal: 880 + 1318 Hz
        pluck(880.0, rt, 0.7, 0.30, out)
        pluck(1318.51, rt, 0.7, 0.18, out)
    # gentle fade out over last 1s
    fade = int(SR)
    for i in range(fade):
        out[len(out) - fade + i] *= (1 - i / fade)
    peak = max(abs(v) for v in out) or 1.0
    scale = 0.85 / peak
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        frames = b"".join(struct.pack("<h", max(-32767, min(32767,
                        int(v * scale * 32767)))) for v in out)
        wf.writeframes(frames)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd), file=sys.stderr)
        print(r.stdout[-2000:], file=sys.stderr)
        print(r.stderr[-2000:], file=sys.stderr)
        sys.exit(1)
    return r


def loudnorm_measure(path):
    r = run(["ffmpeg", "-i", path, "-vn", "-af",
             "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
             "-f", "null", "-"])
    m = re.search(r"\{[^}]*\}", r.stderr, re.S)
    if not m:
        raise RuntimeError("loudnorm measure failed")
    return json.loads(m.group(0))
