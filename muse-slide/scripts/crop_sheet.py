#!/usr/bin/env python3
"""Crop a 2x2 storyboard sheet into the scene's 4 frames (TL, TR, BL, BR = beats 1..4).

  python3 crop_sheet.py scenes/scene03.png --scene 3 --aspect 16:9 --out frames
  python3 crop_sheet.py scenes/scene03.png --scene 3 --aspect 9:16 --out frames

Each quadrant loses --trim px of grid border, is centre-cropped to the target aspect (never
stretched) and resized with Lanczos to 1920x1080 (16:9) or 1080x1920 (9:16), saved as
<out>/sceneNN_K.jpg. Prints each frame's source crop so odd sheets are easy to spot.
"""
import argparse, os
from PIL import Image

SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
ap.add_argument("sheet")
ap.add_argument("--scene", type=int, required=True)
ap.add_argument("--aspect", choices=SIZES, default="16:9")
ap.add_argument("--out", default="frames")
ap.add_argument("--trim", type=int, default=5, help="grid border px removed from every quadrant edge")
a = ap.parse_args()

W, H = SIZES[a.aspect]
im = Image.open(a.sheet).convert("RGB")
sw, sh = im.size
os.makedirs(a.out, exist_ok=True)
for k in range(4):
    cx, cy = k % 2, k // 2
    x0, y0 = cx * sw // 2 + a.trim, cy * sh // 2 + a.trim
    x1, y1 = (cx + 1) * sw // 2 - a.trim, (cy + 1) * sh // 2 - a.trim
    qw, qh = x1 - x0, y1 - y0
    if qw / qh > W / H:                      # too wide: cut the sides
        nw = round(qh * W / H); x0 += (qw - nw) // 2; x1 = x0 + nw
    else:                                    # too tall: cut top and bottom
        nh = round(qw * H / W); y0 += (qh - nh) // 2; y1 = y0 + nh
    out = os.path.join(a.out, f"scene{a.scene:02d}_{k + 1}.jpg")
    im.crop((x0, y0, x1, y1)).resize((W, H), Image.LANCZOS).save(out, quality=94)
    print(f"{out}  from {sw}x{sh} sheet, crop {x1 - x0}x{y1 - y0} at ({x0},{y0})")
