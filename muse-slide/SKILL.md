---
name: muse-slide
description: Part of the my-video-skills package (narration comes from the shared /my-voice skill, or free edge-tts voices when /my-voice is not installed). Turn a script plus character reference images into a narrated slideshow film — each scene is exactly 4 AI-generated images + one voice-over combined into a part=NN.mp4 of exactly 10.000 seconds, with margin-safe zoom, random 0.7s transitions, verified durations and edge checks, presented for approval and joined into final.mp4 only after approval. Use when the user runs /muse-slide (formerly /muse-slideshow) or asks for a video made from a script and reference images in 10-second scenes of 4 images each.
---

# /muse-slide — Script + Reference Images → 10-Second Scene Parts

Born from "The Clever Suitor" production (2026-12-03): 12 scenes × 10s, 48 frames,
English /my-voice narration, all parts verified at exactly 10.000s.
Part of the `my-video-skills` package: every voice-over is made with the sibling
`../my-voice/` skill when it is installed. When it is not, `scripts/narrate.py` falls back
to edge-tts (free Microsoft neural voices) and writes the same `chunks/NNN.wav` layout,
so every later step is unchanged.

## Invocation
`/muse-slide <script or story> [reference images]`
Optional overrides: language, aspect, scenes count, transition length. Defaults below
are the contract; only an explicit user request changes them.

## Locked contract (defaults)
- **Scene = exactly 10.000s.** One clear story beat per scene.
- **Exactly 4 images per scene**, showing the scene's progression in story order.
- **One voice-over per scene, via `scripts/narrate.py`**: /my-voice (`../my-voice/scripts/tts_batch.py`)
  when installed, otherwise edge-tts. Language matches the script unless the user specifies one.
- **Output per scene: `part=NN.mp4`** (literal `part=01.mp4`, `part=02.mp4`, …) in `parts/`.
- **Format: 16:9, 1920×1080, 30fps, H.264 + AAC**, faststart.
- **Zoom on every image** (alternating in/out), **random transition** between images,
  **0.7s each**, all fitted inside the same 10s — a part is never longer or shorter.
- **Approval gate:** present all parts in story order; join `final.mp4` ONLY after the
  user explicitly approves all parts. Final runtime must equal scenes × 10s — verify it.
- If the VO is too long, shorten the narration and regenerate. If shorter, pad with
  silence (`apad`). Never clip speech, never stretch a part.

## Step 1 — Split the script into scenes
- Story order, one beat each. Split long passages into more scenes; condense narration
  rather than cutting story beats.
- Narration sizing (measured): **English ≈ 22–26 words per 10s scene**;
  **Khmer ≈ 110–130 characters per 10s scene** (VoxCPM2 clone and edge-tts `km-KH-SreymomNeural`
  both ≈ 12 chars/sec; edge-tts English ≈ 2.9 words/sec).
- Write `SCENES.md` (beat + panel plan per scene) and `lines.txt` (one VO line per scene).

## Step 2 — Character lock
- From each reference sheet, write a one-line lock per character: face, hairstyle,
  outfit (with colours), proportions, signature props (e.g. buffalo: grey, huge curved
  horns, wooden yoke + rope).
- Repeat the relevant locks verbatim in every image prompt. No change to a character
  unless the script calls for it (e.g. wedding attire in the finale). Check every
  generated sheet against the locks before using it; disclose small defects honestly.

## Step 3 — Generate the images (4 per scene)
- The image tool allows **at most 4 generation calls per user message**. Workaround
  that satisfies "exactly 4 images per scene": generate **one 2×2 storyboard sheet per
  scene** (one call), panels in reading order TL → TR → BL → BR = the scene's 4 beats.
  That is **at most 4 scenes per message**; present those parts, then continue on the
  user's "continue".
- Prompt per sheet: "single 16:9 storyboard sheet, exactly 4 equal panels in a 2x2
  grid, <style>, <setting>, **no text or words anywhere**", the character locks, and
  one sentence per panel describing the progression. Pass only the reference sheets of
  characters appearing in that scene, each followed by the identity label the image
  tool requires.
- Crop each sheet into the 4 frames with PIL: split quadrants, **trim ~4–5px of grid
  border**, **centre-crop to 16:9 — never stretch** (sheets come back in varying aspect
  ratios: 2048×1152, 2240×1120, 1920×1280…), resize to 1920×1080 Lanczos, save as
  `frames/sceneNN_K.jpg` (K = 1..4).

## Step 4 — Voice-over (/my-voice, or edge-tts fallback)
- Batch lines in groups of 4 (matching the image batches) into `voice/`, `voice2/`, …
  each with its own `lines.txt`, and run the bundled wrapper:
  ```bash
  no_proxy=localhost,127.0.0.1 NO_PROXY=localhost,127.0.0.1 \
  python3 ~/.agents/skills/muse-slide/scripts/narrate.py \
    --dir voice --lang english --jobs 2     # --lang khmer for Khmer
  ```
  It prints `engine: my-voice` or `engine: edge (/my-voice not installed)` — tell the user
  which one ran. `--engine my-voice|edge` forces one; args after `--` go to my-voice's
  `tts_batch.py` (e.g. `-- --slow 0.95`).
- **/my-voice engine** (found at `$MY_VOICE_DIR`, `~/.agents/skills/my-voice` or sibling
  `../my-voice/`): VoxCPM2 voice clone. Services rotate automatically (HF Space / appkh
  VoxCPM2 / appkh VoxCPM); report which served each batch (`tts_log.json`).
  **Pitfall:** `gradio_client` can be missing (it vanished after VM replacements). If TTS fails with
  `ModuleNotFoundError: No module named 'gradio_client'`, reinstall first:
  `pip3 install -q gradio_client --break-system-packages --ignore-installed typing_extensions`
- **edge-tts engine** (fallback): needs network and `pip3 install edge-tts`. Default voices
  `en-US-AvaMultilingualNeural` (English) and `km-KH-SreymomNeural` (Khmer); change with
  `--voice <name>` (list: `edge-tts --list-voices`) and speed with `--rate -5%`. Keep ONE voice
  for the whole film — pass the same `--voice` to every batch. The service sometimes closes
  a connection before sending audio; the script retries with back-off, and re-running the
  same command voices only the missing lines.
- Verify every chunk with `ffprobe` — each must be **≤ 10s**
  (typical 6.8–9.2s). Shorten and regenerate any line that runs over (`--redo N`).

## Step 5 — Assemble each part (exactly 10.000s)
Per scene: 4 frames at ~2.5s each, gentle zoom, 3 random transitions of 0.7s at
offsets 2.4 / 4.8 / 7.2 (segments are 3.1s, chain trims to exactly 10s).

**Margin-safe zoom (mandatory — learned the hard way):** never zoom at or below 1.0×;
plain `zoompan` on a 1920×1080 input at z≈1 shows blank/white edges and jitter.
Upscale the input first and keep zoom inside the picture:
```
scale=2560:1440,
zoompan=z='1.12+0.08*on/92'  (zoom in)   or   z='1.20-0.08*on/92'  (zoom out),
        x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=93:s=1920x1080:fps=30
```
Alternate in/out per image (in, out, in, out).

**Random transitions:** pick 3 **distinct** styles per scene from the xfade pool
(fade, dissolve, slideleft/right/up/down, wipeleft/right/up/down, smoothleft/right/
up/down, circleopen, radial, hblur, fadeblack), seeded so the run is reproducible;
log every choice in `TRANSITIONS.md`. Note: `fadeblack` passes through black by
design — if the user wants no black moment at all, swap it for `fade`.

Full filter template (per part, VO = the scene's chunk):
```
[v0][v1]xfade=transition=T1:duration=0.7:offset=2.4[x1];
[x1][v2]xfade=transition=T2:duration=0.7:offset=4.8[x2];
[x2][v3]xfade=transition=T3:duration=0.7:offset=7.2,trim=0:10,setpts=PTS-STARTPTS[v];
[4:a]apad=whole_dur=10,atrim=0:10,asetpts=PTS-STARTPTS,
     aformat=sample_rates=44100:channel_layouts=stereo[a]
```
Encode: `-t 10 -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -r 30 -c:a aac -b:a 192k -movflags +faststart`.
Expect ~35–55s of encode time per part (measured on the original VM); script the whole batch, don't
hand-run parts one by one.

## Step 6 — Verify every part (before presenting)
1. `ffprobe`: duration **exactly 10.000000**, video 1920×1080 30fps, audio present.
2. **Edge-margin check:** sample frames at pure-zoom times (avoid transition windows
   2.4–3.1, 4.8–5.5, 7.2–7.9 — use e.g. t = 1.2, 4.0, 6.4, 9.2) and confirm the 12px
   edge strips are never near-uniform white (lum > 240, std < 6) or black (lum < 15,
   std < 6). Zero flags required.
3. Visually read each storyboard sheet: character consistency, panel order, no text.
4. Keep the narration text, measured VO duration, transition list and checks in the
   project files (`SCENES.md`, `lines.txt`, `TRANSITIONS.md`).

## Step 7 — Present, revise, join
- Present parts in story order as attachments, grouped by the batches they were made
  in, each with a one-line beat summary + VO duration + transitions. Wait for explicit
  approval. Revise only the affected parts if changes are requested, re-verify, and
  present those again.
- **Back up before any rebuild** (`parts_v1_…/`, `parts_v2_…/`); never overwrite the
  only copy of an approved version.
- On full approval, join in order and verify:
  ```bash
  for f in parts/part=*.mp4; do echo "file '$PWD/$f'"; done > join.txt
  ffmpeg -y -f concat -safe 0 -i join.txt -c copy final.mp4
  ffprobe -v error -show_entries format=duration -of csv=p=0 final.mp4   # = scenes × 10
  ```

## Project structure
```
<project>/
  SCENES.md  lines.txt  TRANSITIONS.md
  scenes/  scenes2/ …        # storyboard sheets per batch
  frames/sceneNN_K.jpg       # 4 cropped frames per scene
  voice/  voice2/ …          # narrate.py work dirs (lines.txt + chunks/ + tts_log.json)
  parts/part=NN.mp4
  parts_v1_…/  parts_v2_…/   # backups of earlier versions
  final.mp4                  # only after approval
```

## Pitfalls learned (2026-12-03)
- Image tool: max 4 calls per user message → storyboard-sheet method + batching.
- `gradio_client` vanishes on VM replacement → reinstall before TTS (Step 4).
- /my-voice not installed → `narrate.py` falls back to edge-tts automatically; say so when
  presenting the parts, since the voice differs from the usual VoxCPM2 clone.
- Zoom at z = 1.0 → blank/white margins → oversized input + zoom 1.12–1.20× (Step 5).
- Sheets return in mixed aspect ratios → centre-crop to 16:9, never stretch (Step 3).
- Dissolve transitions can inflate a part's file size several-fold at CRF 18 — normal,
  not a defect.
- A part's name is literally `part=NN.mp4` (with the equals sign) when the user asks
  for that naming — quote paths in shell commands accordingly.
