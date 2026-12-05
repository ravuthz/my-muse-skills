#!/usr/bin/env python3
"""Manage the muse-slide style library in <skill>/references/<style>/.

  python3 styles.py list                         # styles, previews, characters (add --json for machine output)
  python3 styles.py board --out styles_board.jpg # one picture of every preview.webp, numbered, + a "Custom" tile
  python3 styles.py show flat-vector             # one style's style.json and files
  python3 styles.py add --name "Watercolor Village" --images a.png b.png c.png \\
        [--preview a.png] [--description "soft watercolor ..."] [--character grandma=b.png ...]
  python3 styles.py add --name watercolor-village --update --images d.png   # add images to a saved style

A style folder holds:
  preview.webp   the picture shown to the user when choosing a style (16:9-ish, max 1920 px wide)
  style.json     {label, description (the style phrase used in every image prompt),
                  characters: {role: {file, lock}}, samples: [...], props: [...]}
  *.png|webp|jpg character sheets, style samples and prop sheets passed to the image tool
New styles are saved for every later run. The library lives next to this script (the real
path, so a symlinked skill still writes into its own repo).
"""
import argparse, json, os, re, shutil, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

REF = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "references")
IMG_EXT = (".png", ".webp", ".jpg", ".jpeg")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "style"


def preview_of(d):
    for ext in (".webp", ".png", ".jpg", ".jpeg"):
        p = os.path.join(d, "preview" + ext)
        if os.path.exists(p):
            return p
    imgs = sorted(f for f in os.listdir(d) if f.lower().endswith(IMG_EXT))
    return os.path.join(d, imgs[0]) if imgs else None


def load(name):
    d = os.path.join(REF, name)
    meta = {}
    jp = os.path.join(d, "style.json")
    if os.path.exists(jp):
        meta = json.load(open(jp, encoding="utf-8"))
    meta.setdefault("label", name.replace("-", " ").title())
    meta.setdefault("description", "")
    meta.setdefault("characters", {})
    meta["name"], meta["dir"], meta["preview"] = name, d, preview_of(d)
    meta["files"] = sorted(f for f in os.listdir(d) if f.lower().endswith(IMG_EXT))
    return meta


def styles():
    if not os.path.isdir(REF):
        return []
    return [load(n) for n in sorted(os.listdir(REF)) if os.path.isdir(os.path.join(REF, n)) and not n.startswith(".")]


def font(size):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Unicode.ttf"):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    return ImageFont.load_default()


def cmd_list(a):
    ss = styles()
    if a.json:
        print(json.dumps([{k: s[k] for k in ("name", "label", "description", "preview", "characters", "files")}
                          for s in ss], ensure_ascii=False, indent=1))
        return
    for i, s in enumerate(ss, 1):
        print(f"{i}. {s['name']} — {s['label']}")
        print(f"   preview: {s['preview']}")
        if s["description"]:
            print(f"   style: {s['description']}")
        if s["characters"]:
            print("   characters: " + ", ".join(s["characters"]))
    print(f"{len(ss) + 1}. custom — attach your own reference images (saved as a new style)")


def cmd_board(a):
    ss = styles()
    tw, th, pad, cap = 640, 400, 24, 64
    tiles = ss + [None]
    cols = min(a.cols, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    W, H = cols * tw + (cols + 1) * pad, rows * (th + cap) + (rows + 1) * pad
    board = Image.new("RGB", (W, H), (246, 242, 234))
    d = ImageDraw.Draw(board)
    f1, f2 = font(30), font(22)
    for i, s in enumerate(tiles):
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + cap + pad)
        if s and s["preview"]:
            im = ImageOps.fit(Image.open(s["preview"]).convert("RGB"), (tw, th), Image.LANCZOS)
            board.paste(im, (x, y))
            title, sub = f"{i + 1}. {s['label']}", s["name"]
        else:
            d.rectangle([x, y, x + tw, y + th], fill=(255, 255, 255), outline=(180, 170, 160), width=3)
            d.text((x + tw / 2, y + th / 2), "+", font=font(140), fill=(180, 170, 160), anchor="mm")
            title, sub = f"{i + 1}. Custom", "attach your own reference images"
        d.text((x + 4, y + th + 8), title, font=f1, fill=(40, 40, 40))
        d.text((x + 4, y + th + 40), sub, font=f2, fill=(110, 110, 110))
    board.save(a.out, quality=88)
    print(a.out)


def cmd_show(a):
    s = load(a.name) if os.path.isdir(os.path.join(REF, a.name)) else sys.exit(f"no style '{a.name}' in {REF}")
    print(json.dumps(s, ensure_ascii=False, indent=1))


def save_preview(src, dst):
    im = Image.open(src).convert("RGB")
    im.thumbnail((1920, 1920), Image.LANCZOS)
    im.save(dst, "WEBP", quality=88)


def collage(paths, dst):
    ims = [ImageOps.fit(Image.open(p).convert("RGB"), (960, 540), Image.LANCZOS) for p in paths[:4]]
    if len(ims) == 3:
        ims.append(Image.new("RGB", (960, 540), (246, 242, 234)))
    cols = 1 if len(ims) == 1 else 2
    rows = (len(ims) + cols - 1) // cols
    c = Image.new("RGB", (960 * cols, 540 * rows), (246, 242, 234))
    for i, im in enumerate(ims):
        c.paste(im, ((i % cols) * 960, (i // cols) * 540))
    c.save(dst, "WEBP", quality=88)


def cmd_add(a):
    name = slug(a.name)
    d = os.path.join(REF, name)
    if os.path.exists(d) and not a.update:
        sys.exit(f"style '{name}' already exists; pass --update to add images to it, or pick another --name")
    os.makedirs(d, exist_ok=True)
    jp = os.path.join(d, "style.json")
    meta = json.load(open(jp, encoding="utf-8")) if os.path.exists(jp) else {
        "label": a.name if a.name != name else name.replace("-", " ").title(),
        "description": "", "characters": {}, "samples": [], "props": []}
    roles = dict(c.split("=", 1) for c in a.character)
    copied = []
    for src in a.images + list(roles.values()):
        if not os.path.isfile(src):
            sys.exit(f"missing image: {src}")
        Image.open(src).verify()
        base = os.path.basename(src)
        if base.lower().startswith("preview."):
            base = "sample-" + base
        dst = os.path.join(d, base)
        if os.path.abspath(src) != os.path.abspath(dst) and dst not in copied:
            shutil.copy2(src, dst)
        if dst not in copied:
            copied.append(dst)
    for role, src in roles.items():
        meta["characters"].setdefault(slug(role), {})["file"] = os.path.basename(src)
        meta["characters"][slug(role)].setdefault("lock", "")
    char_files = {c.get("file") for c in meta["characters"].values()}
    for p in copied:
        b = os.path.basename(p)
        if b not in char_files and b not in meta.setdefault("samples", []):
            meta["samples"].append(b)
    if a.description:
        meta["description"] = a.description
    pv = os.path.join(d, "preview.webp")
    if a.preview:
        save_preview(a.preview, pv)
    elif not os.path.exists(pv):
        collage(copied, pv) if len(copied) > 1 else save_preview(copied[0], pv)
    json.dump(meta, open(jp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"saved style '{name}' in {d} ({len(copied)} image(s), preview {pv})")
    if not meta["description"] or any(not c.get("lock") for c in meta["characters"].values()):
        print("next: look at the images and fill style.json 'description' and each character 'lock'")


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
sub = ap.add_subparsers(dest="cmd", required=True)
p = sub.add_parser("list"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_list)
p = sub.add_parser("board"); p.add_argument("--out", default="styles_board.jpg"); p.add_argument("--cols", type=int, default=3)
p.set_defaults(fn=cmd_board)
p = sub.add_parser("show"); p.add_argument("name"); p.set_defaults(fn=cmd_show)
p = sub.add_parser("add"); p.add_argument("--name", required=True); p.add_argument("--images", nargs="+", default=[])
p.add_argument("--preview"); p.add_argument("--description"); p.add_argument("--update", action="store_true")
p.add_argument("--character", action="append", default=[], help="role=path, e.g. father=sheet.png (repeatable)")
p.set_defaults(fn=cmd_add)
a = ap.parse_args()
if a.cmd == "add" and not a.images and not a.character:
    sys.exit("add needs --images and/or --character role=path")
a.fn(a)
