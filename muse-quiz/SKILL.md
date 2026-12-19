---
name: muse-quiz
description: Muse Quiz - build "Guess the Animal" quiz videos (1920x1080, config-driven) from a photo set with trilingual names, a cute animated pastel background (drifting clouds, twinkling sparkles, floating paw prints, bubbles), and lively picture-question animations (bouncy pop-in, gentle float/tilt, bouncing '?' badge, sparkling loading bar). Includes a welcome/title hook with 3 rounded photo cards, per-animal 3-second guessing, and an answer stage where each language's name appears 2 seconds before it is spoken (English, Khmer, Chinese) with a highlight/pulse effect on the line being read, smooth music ducking during speech, and configurable narration tempo. Narration is made with the sibling /my-voice skill (Khmer voice for Khmer, English voice for English AND Chinese), or with free edge-tts voices when /my-voice is not installed. Use when the user asks for a guess-the-animal / guess-the-flag style quiz video, a trilingual animal quiz, or reuses the ai-video-editor quiz format.
---

# Muse Quiz

Reusable builder for the "Guess {number} animals in 3 seconds" quiz format
first built in `~/workspace/ai-video-editor/` (10-animal sample, v4).
Everything visual and audio is driven by the project's `config.json` - never
hard-code welcome text, titles, fonts, positions, animations, or timings in the
builder.

## Project layout (in the user's project, e.g. ai-video-editor)

```
config.json                  # all user-facing settings (schema below)
assets/animals/names.json    # 100 entries: id, slug, english, khmer, chinese, file
assets/animals/NNN_slug.jpg  # one photo per animal (free-license Wikipedia/Wikimedia, max 800px)
narration/{en,kh,zh}/lines.txt + chunks/   # narrate.py output (/my-voice or edge-tts), one chunk per animal per language
build_quiz.py                # copy of scripts/build_quiz.py
frames_base.py               # copy of scripts/frames_base.py (helpers it imports)
exports/                     # finished videos
```

## Workflow

1. **Assets.** If the animal set does not exist, build it: 100 unique animals,
   one real free-license photo each from the Wikipedia summary/pageimages API
   (Wikimedia Commons search as fallback; disambiguate titles like
   "Turkey (bird)", "Kiwi (bird)"), converted to RGB JPEG max 800px, named
   `NNN_slug.jpg`. Verify: all files PIL-openable, no duplicate hashes.
   Write `names.json` with the trilingual names (template:
   `templates/names.example.json`).
2. **Config.** Copy `templates/config.example.json` to the project root as
   `config.json` and fill it with the user (schema below). Pick from fonts
   actually installed (`fc-list`): Inter Black or Noto Sans Black for
   welcome/title, Noto Sans Bold for scene text; the answer lines need THREE
   fonts (Latin / Khmer / CJK) because no single font covers all three scripts.
3. **Narration - via the bundled `scripts/narrate.py`**: it runs the sibling
   `../my-voice` skill when installed and falls back to edge-tts when it is not
   (never copy a TTS script into the project). One batch per language under
   `narration/` (`lines.txt` = one name per animal, in `animals` order):
   `en` = English names, `kh` = Khmer names, `zh` = Chinese names.
   ```bash
   S=~/.agents/skills/muse-quiz/scripts
   python3 $S/narrate.py --dir narration/en --lang english
   python3 $S/narrate.py --dir narration/kh --lang khmer
   python3 $S/narrate.py --dir narration/zh --lang chinese
   ```
   The first line printed says `engine: my-voice` or `engine: edge (/my-voice not
   installed)`; report it to the user. `--engine my-voice|edge` forces one.
   - **/my-voice voices** (user's standing rule for this format): **Khmer voice
     (voices/khmer.mp3) for Khmer; English voice (voices/english.mp3) for
     English and for Chinese** - `--lang chinese` runs my-voice with
     `--lang english` so it uses the English reference. If bundled voice files
     are absent, create one consistent English and one Khmer reference clip via
     `-- --design "..."` and clone those across all chunks.
   - **edge-tts fallback voices** (needs network and `pip3 install edge-tts`):
     `km-KH-SreymomNeural` for Khmer, `en-US-AvaMultilingualNeural` for English,
     `zh-CN-XiaoxiaoNeural` for Chinese (native pronunciation of short names).
     To keep one voice for English and Chinese as the rule above intends, run
     the Chinese batch with `--voice en-US-AvaMultilingualNeural`. Override any
     voice with `--voice` or `EDGE_VOICE_<LANG>`; list them with
     `edge-tts --list-voices`. Keep `narration.tempo` for speed (the builder
     applies it); leave `--rate` at its default.
4. **Build.** `python3 build_quiz.py` in the project root. It cleans the
   chunks (my-voice §3 recipe: cleanup -> measure -> ONE fixed gain to
   -18 LUFS + optional `narration.tempo` speed adjustment), renders all
   animated stages on the cute pastel background, mixes narration over a soft
   pluck-music bed that smoothly ducks during each spoken answer with a ding at
   each reveal, and masters to ~-14 LUFS with iterated fixed-gain + `alimiter`
   passes.
5. **Verify before delivering** (see QC checklist). Never deliver an
   unverified render.

## config.json schema

```jsonc
{
  "welcome": { "text": "Welcom back to MY QUIZ",          // user's spelling kept verbatim
               "font_name": "Inter Black", "font_file": ".../Inter-Black.otf",
               "font_size": 96, "color": "#FFC125",
               "images": [74, 43, 5] },                    // first 3 random animal ids, fixed once chosen
  "title":   { "text": "Guess {number} animals in 3 seconds",
               "font_name": "Inter Black", "font_file": ".../Inter-Black.otf",
               "font_size": 112, "color": "#FFFFFF" },
  "background": { "style": "cute_pastel",                  // "cute_pastel" (default) or "dark_blur"
                  "palette": ["#8BD3FF", "#DDF6EA", "#FFF4C8"],
                  "elements": ["clouds", "sparkles", "paws", "bubbles"] },
  "question_animation": { "style": "pop_wiggle",           // "pop_wiggle" (default) or "none"
                          "pop_in_seconds": 0.35,          // bouncy overshoot entrance
                          "float_px": 10,                  // vertical bob amplitude
                          "tilt_deg": 2.0,                 // gentle playful tilt angle
                          "show_question_badge": true },   // bouncing '?' badge on corner
  "every_scene": { "title": "Can you guest this animal?",  // user's spelling kept verbatim
               "level": "top-left", "number": "top-right",
               "font_name": "Noto Sans Bold", "font_file": "...", "font_size": 52,
               "color": "#FFFFFF", "number_color": "#FFC125" },
  "answer":  { "preview_seconds": 2,
               "speaking_effect": "highlight_pulse",
               "layout": "one_line",
               "fonts": { "latin": {...}, "khmer": {...}, "chinese": {...} },
               "color": "#FFFFFF", "highlight_color": "#FFC125" },
  "animals": [1, 5, 21, 41, 43, 45, 71, 74, 76, 90],
  "number": 10,
  "levels": ["EASY","EASY","EASY","MEDIUM","MEDIUM","MEDIUM","HARD","HARD","IMPOSSIBLE","IMPOSSIBLE"],
  "hook_seconds": 4,
  "guess_seconds": 3,
  "audio":   { "background_music": 0.12,                   // soft music bed (12%)
               "duck_during_speech": 0.22,                 // smoothly ducks music ~-13 dB when speaking
               "narration": 1.00,
               "sound_effect": 0.40 },
  "narration": { "order": ["english", "khmer", "chinese"],
                 "tempo": 0.95,                            // 5% slower speech (pitch-preserved)
                 "voices": {"english": "my-voice english.mp3", "khmer": "my-voice khmer.mp3",
                            "chinese": "my-voice english.mp3"},
                 "fallback_voices": {"english": "edge-tts en-US-AvaMultilingualNeural",   // used when /my-voice
                                     "khmer": "edge-tts km-KH-SreymomNeural",             // is not installed
                                     "chinese": "edge-tts zh-CN-XiaoxiaoNeural"},
                 "dirs": {"english": "narration/en", "khmer": "narration/kh", "chinese": "narration/zh"} }
}
```

(Keep the user's exact welcome/title/scene-title spellings, including "Welcom"
and "guest", unless they correct them.)

## Format rules (the user's standing rules for this format)

- **Cute animated background (`background.style = "cute_pastel"`):** soft pastel
  sky-to-sunshine gradient with rolling meadow hills, drifting fluffy clouds,
  twinkling sparkles, floating cute paw prints, and rising translucent bubbles
  continuously animated across hook, guess, answer, and end card.
- **Hook, 3-5 seconds:** welcome + title + the 3 `welcome.images` with gentle
  staggered pop-in and float. The 3 photos are ALWAYS the config's first 3
  images, cover-cropped to the SAME aspect ratio (560x440), shown as **rounded
  cards with a drop shadow and NO white background/frame**.
- **Guess stage (picture question animation):** rounded sticker-style animal
  photo card that **pops in with a bouncy spring** (`pop_in_seconds = 0.35`),
  **gently floats and tilts** (`float_px = 10`, `tilt_deg = 2.0`), displays a
  **bouncing `?` badge** on the top-right corner, plus scene title, level,
  number, and an **animated loading bar with a moving sparkle glint** filling
  over `guess_seconds` (3 s).
- **Answer stage, per language:** photo settles cleanly (no wiggle or `?` badge)
  while the cute background keeps flowing. All three names sit on **ONE line**
  (`answer.layout = "one_line"` - "English • ខ្មែរ • 中文", auto-shrunk if
  needed). Each language's segment **appears 2 seconds before** its narration
  speaks it; while spoken it gets the **speaking effect** (yellow highlight,
  dark pill behind that segment only, gentle pulse). Order: English -> Khmer ->
  Chinese. Then a 0.5 s settle with all three segments white.
- **End card** 3 s on the cute animated background with a soft floating card.
- **Audio mix:** pentatonic pluck bed + reveal dings on a separate SFX track.
  Default levels from `config.audio`: **background music 12 %** (smoothly
  ducked by `duck_during_speech = 0.22` during every spoken answer),
  **narration 100 %** at **0.95x tempo** (5% slower, pitch-preserved), and
  **sound effect 40 %**. Master ~-14 LUFS, TP <= -0.2.

## Hard-won lessons (do not relearn these)

- **Loading bar:** draw in PIL at 10 fps then convert to `fps=30`. Verify yellow
  fill % at start/middle/end of a guess (expect ~10 % / 50 % / 95 %).
- **Temp dir:** `/tmp` is a 512 MB tmpfs and frame PNGs overflow it. Always write
  temp frames under the project's `.buildtmp/`.
- **Speaking-segment sync:** pad frame-sequence segments with
  `tpad=stop_mode=clone` + `-t <exact_t>` so video never drifts ahead of audio.
- **Short-word TTS chunks:** silence-removal can eat quiet one-syllable words.
  Keep the near-silent fallback (`I < -35.0`) and check build logs for fallback
  lines.
- **Khmer text:** render as ONE string with Pillow RAQM (`NotoSansKhmer`); draw
  mixed-script lines segment-by-segment in each script's own font.
- **Loudness:** iterate fixed-gain + `alimiter=limit=0.84` until within 0.6 LU
  of -14 LUFS.
- **TTS services:** /my-voice falls back appkh VoxCPM3 -> HF Space -> appkh VoxCPM2 -> appkh
  VoxCPM; without /my-voice, `narrate.py` uses edge-tts. Report which served each
  batch (`narration/*/tts_log.json`).
- **edge-tts drops connections** now and then ("closed the connection before
  sending any audio"); `narrate.py` retries with back-off, and re-running the
  same command voices only the missing chunks.

## QC checklist (all must pass before delivery)

- [ ] ffprobe: 1920x1080, 30 fps, H.264 + AAC; duration within +/-0.5 s of target
- [ ] Loudness measured on final file: -14 +/- 0.6 LUFS, TP <= -0.2 dBTP
- [ ] Hook frame viewed: cute animated pastel background, welcome + title crisp,
      3 cards same size, rounded, shadowed, no white frame
- [ ] Guess frames viewed & measured: animated photo pop-in/tilt + bouncing `?`
      badge visible; loading bar ~10 % / 50 % / 95 %
- [ ] Answer frames viewed: photo steady without `?`, preview shows only lines
      due so far, speaking line highlighted yellow on dark pill
- [ ] Audio spot-check: speaking windows clearly louder than guess windows
      (music ducks cleanly during speech), including fallback chunks and the
      last animal
- [ ] Names on screen match `names.json` exactly in all three languages
