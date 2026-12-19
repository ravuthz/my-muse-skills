---
name: muse-slide
description: Part of the my-video-skills package (narration comes from the shared /my-voice skill, or free edge-tts voices when /my-voice is not installed). Turn a topic, or the user's own script and/or voice-over, into a narrated slideshow film in a chosen art style — the user picks a saved style from its preview pictures (flat-vector, pixar-disney, …) or attaches new reference images that are saved as a style for next time, and picks 16:9 (default) or 9:16. Each scene is exactly 4 AI-generated images + one voice-over combined into a part=NN.mp4 of exactly 10.000 seconds, with margin-safe zoom, random 0.7s transitions, verified durations and edge checks, presented for approval and joined into final.mp4 only after approval. Use when the user runs /muse-slide (formerly /muse-slideshow) or asks for a slideshow / storyboard video from a topic, a script or reference images in 10-second scenes of 4 images each.
---

# /muse-slide — Topic or Script + Style → 10-Second Scene Parts

Born from "The Clever Suitor" production (2026-12-03): 12 scenes × 10s, 48 frames,
English /my-voice narration, all parts verified at exactly 10.000s.
Part of the `my-video-skills` package: every voice-over is made with the sibling
`../my-voice/` skill when it is installed. When it is not, `scripts/narrate.py` falls back
to edge-tts (free Microsoft neural voices) and writes the same `chunks/NNN.wav` layout,
so every later step is unchanged.

`$SK` below = this skill's folder (`~/.agents/skills/muse-slide`).

## Invocation
`/muse-slide [topic | script] [reference images] [voice-over audio]`
Optional overrides: `--style <name>`, `--aspect 16:9|9:16`, language, scene count,
transition length. Anything given in the invocation is not asked again in Step 0.

## Locked contract (defaults)
- **Scene = exactly 10.000s.** One clear story beat per scene.
- **Exactly 4 images per scene**, showing the scene's progression in story order.
- **One voice-over per scene**: generated with `scripts/narrate.py` (/my-voice when installed,
  otherwise edge-tts), or cut from the user's own recording with `scripts/split_voice.py`.
- **Output per scene: `part=NN.mp4`** (literal `part=01.mp4`, `part=02.mp4`, …) in `parts/`.
- **Format: 16:9 1920×1080 (default) or 9:16 1080×1920, 30fps, H.264 + AAC**, faststart.
- **Zoom on every image** (alternating in/out), **random transition** between images,
  **0.7s each**, all fitted inside the same 10s — a part is never longer or shorter.
- **Approval gate:** present all parts in story order; join `final.mp4` ONLY after the
  user explicitly approves all parts. Final runtime must equal scenes × 10s — verify it.
- If the VO is too long, shorten the narration and regenerate. If shorter, pad with
  silence (`apad`). Never clip speech, never stretch a part.

## Step 0 — Setup choices (one round of questions, before any generation)
Ask everything the invocation did not already answer in ONE message (use the
AskUserQuestion tool when the agent has it), defaults first and marked:

1. **Content source**
   - **Generate here from a topic (default)** — you write the story, the scene script and
     the narration, then voice it. Ask for the topic if none was given.
   - **Custom script** — the user pastes or attaches the story/script; you split it into
     scenes and voice it.
   - **Custom script + custom voice-over** — the user attaches both; their recording is cut
     into scenes, nothing is voiced here.
   - **Custom voice-over only** — the user attaches a recording; it is cut into scenes and
     transcribed to plan the images.
2. **Style** — show the saved styles before asking:
   ```bash
   python3 $SK/scripts/styles.py board --out styles_board.jpg   # numbered previews + "Custom" tile
   python3 $SK/scripts/styles.py list                           # names, style phrase, characters
   ```
   Show `styles_board.jpg` and each style's `references/<style>/preview.webp` (attach them or
   give their full paths), then offer every style by name plus **Custom — attach new
   reference images**. Default: the first style listed (`flat-vector`).
   For **Custom**, ask for the images and a style name, then save it for next time:
   ```bash
   python3 $SK/scripts/styles.py add --name "<Style Name>" --images <img>… \
     [--character <role>=<sheet>]… [--preview <best overall picture>] [--description "<style phrase>"]
   ```
   Then look at the saved images and fill `references/<style>/style.json`: `description` (one
   style phrase used in every image prompt) and a `lock` for every character (face, hair,
   outfit with colours, proportions, signature props). Tell the user the style is saved
   and will appear on the board next time. To add images to a saved style:
   `styles.py add --name <style> --update --images …`.
3. **Aspect** — **16:9 landscape, 1920×1080 (default)** or **9:16 vertical, 1080×1920**.
4. **Language** of the narration (generated content) — English by default; Khmer on request.
   Custom scripts and recordings keep their own language.

Record the answers in `project.json` (`{"content", "style", "aspect", "language",
"engine"}`) so a later session can resume with the same choices.

## Step 1 — Script and scenes
- **Generated from a topic:** write a short story with a clear beginning, turn and ending,
  sized to the scene count (default 8 scenes ≈ 80 s unless the user asks for a length).
  Use the chosen style's saved characters when they fit the story; invent new ones only
  when needed (and lock them in Step 2).
- **Custom script:** keep the user's wording; split long passages into more scenes and
  condense narration rather than cutting story beats.
- **Custom voice-over:** the scene count comes from the recording (Step 4). Use the user's
  script for the text when given; otherwise transcribe the chunks
  (`python3 ~/.agents/skills/my-voice/scripts/transcribe.py voice/chunks/NNN.wav --language English`
  if /my-voice is installed) or ask the user to paste the words.
- Story order, one beat each.
- Narration sizing (measured): **English ≈ 22–26 words per 10s scene**;
  **Khmer ≈ 110–130 characters per 10s scene** (VoxCPM2 clone and edge-tts `km-KH-SreymomNeural`
  both ≈ 12 chars/sec; edge-tts English ≈ 2.9 words/sec).
- Write `SCENES.md` (beat + 4-panel plan per scene) and `voice/lines.txt` (one VO line per
  scene).
- **Script gate (generated or rewritten scripts):** show the scene list with each VO line
  and get an OK before generating images or voice. A user's own script and recording skip
  this gate.

## Step 2 — Character lock
- Start from `references/<style>/style.json`: reuse the saved `lock` of every character in
  the story verbatim. For a character with no lock, or a new one, write a one-line lock
  (face, hairstyle, outfit with colours, proportions, signature props — e.g. buffalo:
  grey, huge curved horns, wooden yoke + rope) and save it back into `style.json` when it
  belongs to that style's cast.
- Repeat the relevant locks verbatim in every image prompt. No change to a character
  unless the script calls for it (e.g. wedding attire in the finale). Check every
  generated sheet against the locks before using it; disclose small defects honestly.

## Step 3 — Generate the images (4 per scene)
- The image tool allows **at most 4 generation calls per user message**. Workaround
  that satisfies "exactly 4 images per scene": generate **one 2×2 storyboard sheet per
  scene** (one call), panels in reading order TL → TR → BL → BR = the scene's 4 beats.
  That is **at most 4 scenes per message**; present those parts, then continue on the
  user's "continue".
- Prompt per sheet: "single **<16:9 landscape | 9:16 vertical>** storyboard sheet, exactly 4
  equal **<landscape | tall portrait>** panels in a 2x2 grid, <style.json description>,
  <setting>, **no text or words anywhere**", the character locks, and one sentence per panel
  describing the progression. For 9:16 ask for a vertical composition with the subject
  centred (the frame is tall and narrow). Pass the reference sheets of only the characters
  appearing in that scene (from `references/<style>/`), plus one style sample or the preview
  for the look, each followed by the identity label the image tool requires.
- Crop each sheet into the 4 frames — split quadrants, trim the grid border, **centre-crop to
  the chosen aspect, never stretch** (sheets come back in varying ratios: 2048×1152,
  2240×1120, 1920×1280…), Lanczos resize:
  ```bash
  python3 $SK/scripts/crop_sheet.py scenes/scene03.png --scene 3 --aspect 16:9 --out frames
  ```
  → `frames/scene03_1.jpg … _4.jpg` at 1920×1080 (or 1080×1920 with `--aspect 9:16`).

## Step 4 — Voice-over
**Generated (default):** voice `voice/lines.txt` once the script is approved (all lines in
one run; resumable):
```bash
no_proxy=localhost,127.0.0.1 NO_PROXY=localhost,127.0.0.1 \
python3 $SK/scripts/narrate.py --dir voice --lang english --jobs 2     # --lang khmer for Khmer
```
- It prints `engine: my-voice` or `engine: edge (/my-voice not installed)` — tell the user
  which one ran. `--engine my-voice|edge` forces one; args after `--` go to my-voice's
  `tts_batch.py` (e.g. `-- --slow 0.95`). `--redo N` re-voices a revised line.
- **/my-voice engine** (found at `$MY_VOICE_DIR`, `~/.agents/skills/my-voice` or sibling
  `../my-voice/`): VoxCPM2 voice clone. Services rotate automatically (appkh VoxCPM3 / HF Space / appkh
  VoxCPM2 / appkh VoxCPM); report which served the batch (`voice/tts_log.json`).
  **Pitfall:** `gradio_client` can be missing (it vanished after VM replacements). If TTS fails with
  `ModuleNotFoundError: No module named 'gradio_client'`, reinstall first:
  `pip3 install -q gradio_client --break-system-packages --ignore-installed typing_extensions`
- **edge-tts engine** (fallback): needs network and `pip3 install edge-tts`. Default voices
  `en-US-AvaMultilingualNeural` (English) and `km-KH-SreymomNeural` (Khmer); change with
  `--voice <name>` (list: `edge-tts --list-voices`) and speed with `--rate -5%`. Keep ONE voice
  for the whole film. The service sometimes closes a connection before sending audio; the
  script retries with back-off, and re-running the same command voices only missing lines.

**Custom voice-over:** cut the user's recording into one chunk per scene:
```bash
python3 $SK/scripts/split_voice.py narration.mp3 --out voice          # one track: cut at pauses
python3 $SK/scripts/split_voice.py s01.m4a s02.m4a … --out voice      # one file per scene
```
It packs speech into chunks ≤ 9.6 s, cutting only in pauses, and exits 1 if a chunk is
still too long (a sentence with no pause): ask the user to re-record or split that part.
The number of chunks = the number of scenes; write one line per chunk into `voice/lines.txt`
(the words spoken) so Step 1 can plan each scene's panels.

**Either way:** verify every chunk with `ffprobe` — each must be **≤ 10s** (typical
6.8–9.2s). Shorten and regenerate any generated line that runs over.

## Step 5 — Assemble each part (exactly 10.000s)
Per scene: 4 frames at ~2.5s each, gentle zoom, 3 random transitions of 0.7s at
offsets 2.4 / 4.8 / 7.2 (segments are 3.1s, chain trims to exactly 10s).

Sizes by aspect:

| aspect | frames / output `s=` | upscale before zoompan |
|---|---|---|
| 16:9 (default) | 1920x1080 | `scale=2560:1440` |
| 9:16 | 1080x1920 | `scale=1440:2560` |

**Margin-safe zoom (mandatory — learned the hard way):** never zoom at or below 1.0×;
plain `zoompan` on a frame-sized input at z≈1 shows blank/white edges and jitter.
Upscale the input first and keep zoom inside the picture (16:9 shown; use the 9:16 row
of the table for vertical):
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

Full filter template (per part, VO = the scene's chunk `voice/chunks/NNN.wav`):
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
1. `ffprobe`: duration **exactly 10.000000**, video at the chosen size (1920×1080 or
   1080×1920) 30fps, audio present.
2. **Edge-margin check:** sample frames at pure-zoom times (avoid transition windows
   2.4–3.1, 4.8–5.5, 7.2–7.9 — use e.g. t = 1.2, 4.0, 6.4, 9.2) and confirm the 12px
   edge strips are never near-uniform white (lum > 240, std < 6) or black (lum < 15,
   std < 6). Zero flags required.
3. Visually read each storyboard sheet: character consistency with the style's locks,
   panel order, no text.
4. Keep the narration text, measured VO duration, transition list and checks in the
   project files (`SCENES.md`, `voice/lines.txt`, `TRANSITIONS.md`).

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

## Style library (`references/`)
```
references/<style>/
  preview.webp       shown on the style board when the user picks a style
  style.json         label, description (style phrase), characters {role: {file, lock}}, samples, props
  <role>.png …       character turnaround sheets; style samples; prop sheets
```
Saved styles: `flat-vector` (flat 2D vector children's-book look) and `pixar-disney`
(Pixar/Disney-style 3D render), both with the same family cast (father, mother,
elder-sister, baby; pixar-disney also has the boy `top` and a toys prop sheet).
`styles.py add` writes into the skill's real folder, so a new style is kept for every
later run (and can be committed with the skill).

## Project structure
```
<project>/
  project.json               # Step 0 choices: content, style, aspect, language, engine
  styles_board.jpg           # the style board shown in Step 0
  SCENES.md  TRANSITIONS.md
  scenes/                    # storyboard sheets
  frames/sceneNN_K.jpg       # 4 cropped frames per scene
  voice/                     # lines.txt + chunks/NNN.wav + tts_log.json (or split.json)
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
- Sheets return in mixed aspect ratios → `crop_sheet.py` centre-crops to the chosen aspect,
  never stretches (Step 3). A 9:16 frame cut from a landscape sheet loses most of the
  panel — always ask for a vertical sheet with tall panels when the aspect is 9:16.
- Dissolve transitions can inflate a part's file size several-fold at CRF 18 — normal,
  not a defect.
- A part's name is literally `part=NN.mp4` (with the equals sign) when the user asks
  for that naming — quote paths in shell commands accordingly.
