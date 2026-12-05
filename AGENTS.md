# my-muse-skills

Agent skills for narrated videos. Each top-level folder is one self-contained skill, symlinked
into `~/.agents/skills/<skill-name>`. Edit them here, never through the symlink target of another
package, and don't use skills-manager-cli.

| Skill | What it makes | Entry |
|---|---|---|
| `muse-slide/` | Topic or user script/voice-over + a chosen style → 10.000 s scene parts (4 images + 1 voice-over each, 16:9 or 9:16), joined into `final.mp4` after approval | `SKILL.md`, `README.md`, `scripts/`, `references/` |
| `muse-quiz/` | Config-driven "Guess the animal" quiz videos with trilingual (English / Khmer / Chinese) narration | `SKILL.md`, `scripts/build_quiz.py`, `templates/` |

## Narration rule (both skills)

- All voice-over goes through the skill's own `scripts/narrate.py`. It uses the sibling
  **/my-voice** skill (`my-voice/scripts/tts_batch.py`, VoxCPM2 voice clone) when it is installed
  and falls back to **edge-tts** (free Microsoft neural voices, needs network and
  `pip3 install edge-tts`) when it is not.
- /my-voice is looked up at `$MY_VOICE_DIR`, then `~/.agents/skills/my-voice`, then a sibling
  `../my-voice/`. `--engine my-voice|edge` forces an engine.
- Both engines write the same layout: `<dir>/lines.txt` → `<dir>/chunks/NNN.txt` + `NNN.wav`
  (44.1 kHz mono) + `<dir>/tts_log.json`, resumable, with `--redo` / `--only`. Downstream steps
  (part assembly, `build_quiz.py` cleanup) must not depend on which engine ran.
- Default edge voices: English `en-US-AvaMultilingualNeural`, Khmer `km-KH-SreymomNeural`,
  Chinese `zh-CN-XiaoxiaoNeural`; override with `--voice` or `EDGE_VOICE_<LANG>`.
- Always tell the user which engine (and /my-voice service or edge voice) voiced each batch.
- Don't copy /my-voice scripts or voice files into these skills.

## muse-slide setup and style library

- Before generating anything, muse-slide asks in one round: content source (generate from a
  topic — default · custom script · custom script + voice-over · custom voice-over), style,
  aspect (16:9 default · 9:16) and narration language. Choices go into the project's
  `project.json`.
- Styles live in `muse-slide/references/<style>/`: `preview.webp` (shown on the style board),
  `style.json` (`label`, `description` style phrase, `characters {role: {file, lock}}`,
  `samples`, `props`) and the image files. Every style needs a `preview.webp` and a
  `style.json`; manage them with `muse-slide/scripts/styles.py` (`list`, `board`, `show`, `add`).
- A custom style the user attaches is saved with `styles.py add` into the skill's real
  folder so it is offered next time; fill its `description` and character `lock`s after
  looking at the images.
- Aspect-dependent values (sheet prompt, `crop_sheet.py --aspect`, zoompan upscale and output
  size, ffprobe check) must stay in step in `muse-slide/SKILL.md` for both 16:9 and 9:16.

## Conventions

- `muse-slide/scripts/narrate.py` and `muse-quiz/scripts/narrate.py` are identical copies (each
  skill must work on its own when symlinked). Change both together; check with
  `cmp muse-slide/scripts/narrate.py muse-quiz/scripts/narrate.py`.
- Keep each skill's locked format contract (durations, sizes, loudness, QC checklist) intact
  unless the user asks to change it; update `SKILL.md` and `README.md` together.
- Render outputs (`exports/`, `.buildtmp/`, `part=NN.mp4`, `final.mp4`) stay out of git (see
  `.gitignore`). Large generated media doesn't belong in the repo.
