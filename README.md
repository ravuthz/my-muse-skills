# my-muse-skills

Agent skills for making narrated videos. Each top-level folder is one self-contained skill.

| Skill                                 | What it makes                                                                                                                                                                                                                                          | Run it with                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------- |
| [`muse-slide/`](muse-slide/README.md) | A topic, or your own script and/or voice-over, turned into a narrated slideshow in a chosen art style. Every scene is exactly 10.000 s with 4 images and 1 voice-over, at 16:9 or 9:16. The scenes are joined into `final.mp4` after you approve them. | `/muse-slide [topic or script] [reference images] [voice-over]` |
| [`muse-quiz/`](muse-quiz/SKILL.md)    | "Guess the animal" quiz videos (1920×1080) driven by a config file, with narration in English, Khmer and Chinese.                                                                                                                                      | `/muse-quiz`                                                    |

## muse-slide styles

Before generating anything, muse-slide shows these previews and asks which style to use. Each style is a folder in [`muse-slide/references/`](muse-slide/references) containing a `preview.webp`, a `style.json` (the style phrase and a text "lock" describing each character) and the character sheets. If you attach your own reference images, they are saved as a new style and offered next time.

### Flat Vector · `flat-vector`

> flat 2D vector children's-book illustration, clean soft outlines, flat pastel colours with gentle shading, big friendly eyes, warm cream background, small doodle stars and hearts

![Flat Vector preview](muse-slide/references/flat-vector/preview.webp)

<table>
  <tr>
    <td align="center"><img src="muse-slide/references/flat-vector/father.png" width="200" alt="father"><br><sub>father</sub></td>
    <td align="center"><img src="muse-slide/references/flat-vector/mother.png" width="200" alt="mother"><br><sub>mother</sub></td>
    <td align="center"><img src="muse-slide/references/flat-vector/elder-sister.png" width="200" alt="elder-sister"><br><sub>elder-sister</sub></td>
    <td align="center"><img src="muse-slide/references/flat-vector/khmema.png" width="200" alt="khmema"><br><sub>khmema</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="4"><img src="muse-slide/references/flat-vector/flat-vector-2.png" width="420" alt="flat-vector sample"><br><sub>sample</sub></td>
     <td align="center" colspan="2"><img src="muse-slide/references/flat-vector/toys.png" width="300" alt="toys prop sheet"><br><sub>props: toys</sub></td>
  </tr>
</table>

### Pixar Disney 3D · `pixar-disney`

> Pixar/Disney-style 3D animated film render, soft global illumination, rounded stylised proportions, large expressive eyes, rich textured fabrics, warm cream studio background

![Pixar Disney 3D preview](muse-slide/references/pixar-disney/preview.webp)

<table>
  <tr>
    <td align="center"><img src="muse-slide/references/pixar-disney/father.png" width="160" alt="father"><br><sub>father</sub></td>
    <td align="center"><img src="muse-slide/references/pixar-disney/mother.png" width="160" alt="mother"><br><sub>mother</sub></td>
    <td align="center"><img src="muse-slide/references/pixar-disney/elder-sister.png" width="160" alt="elder-sister"><br><sub>elder-sister</sub></td>
    <td align="center"><img src="muse-slide/references/pixar-disney/top.png" width="160" alt="top"><br><sub>top</sub></td>
    <td align="center"><img src="muse-slide/references/pixar-disney/khema.png" width="160" alt="khema"><br><sub>khema</sub></td>
  </tr>
  <tr>
    <td align="center" colspan="3"><img src="muse-slide/references/pixar-disney/pixar-disney-2.png" width="420" alt="pixar-disney sample"><br><sub>sample</sub></td>
    <td align="center" colspan="2"><img src="muse-slide/references/pixar-disney/toys.png" width="300" alt="toys prop sheet"><br><sub>props: toys</sub></td>
  </tr>
</table>

### Managing styles

```bash
cd muse-slide
python3 scripts/styles.py list                              # what is saved
python3 scripts/styles.py board --out styles_board.jpg      # one picture of all previews
python3 scripts/styles.py show flat-vector                  # one style's details
python3 scripts/styles.py add --name "My Style" --images a.png b.png --character hero=hero.png
```

## Narration

Both skills voice every line through their own `scripts/narrate.py`:

- It uses the **/my-voice** skill (a VoxCPM2 clone of a reference voice) when that skill is installed. It looks for it at `$MY_VOICE_DIR`, then `~/.agents/skills/my-voice`, then `../my-voice/`.
- Otherwise it falls back to **edge-tts**, Microsoft's free neural voices. This needs a network connection and `pip3 install edge-tts`. The default voices are `en-US-AvaMultilingualNeural` (English), `km-KH-SreymomNeural` (Khmer) and `zh-CN-XiaoxiaoNeural` (Chinese).
- `--engine my-voice|edge` forces one engine. `--voice` or `EDGE_VOICE_<LANG>` overrides the edge voice.

## Install

Each skill is symlinked into the agent skills folder:

```bash
ln -s "$PWD/muse-slide" ~/.agents/skills/muse-slide
ln -s "$PWD/muse-quiz"  ~/.agents/skills/muse-quiz
```

Requirements: `ffmpeg`, Python 3 with Pillow, an image-generation tool in the agent (for muse-slide), and either /my-voice or `edge-tts` for narration.
