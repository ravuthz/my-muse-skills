# muse-slide

Turns a topic, or your own script and/or voice-over, into a narrated slideshow film in a chosen art style. Every scene runs exactly 10.000 s and has:

- **4 generated images**, made as one 2×2 storyboard sheet per scene and cropped to the chosen aspect (never stretched).
- **One voice-over**, generated with `/my-voice` (or free edge-tts voices when `/my-voice` is not installed), or cut from your own recording.
- **Margin-safe zoom** on every image and 3 random 0.7 s transitions.

Each scene is saved as `parts/part=NN.mp4` and checked for its length and for blank edges. The parts are joined into `final.mp4` only after you approve them.

Run it with `/muse-slide [topic or script] [reference images] [voice-over]`. Before anything is generated it asks:

| Choice | Options (default first) |
|---|---|
| Content | generate the script and voice-over here from a topic · your script · your script + your voice-over · your voice-over only |
| Style | a saved style, picked from its preview picture · custom: attach new reference images (saved as a new style for next time) |
| Aspect | 16:9 (1920×1080) · 9:16 (1080×1920) |
| Language | English · Khmer |

The agent instructions are in [SKILL.md](SKILL.md).

## Styles

Saved styles live in `references/<style>/` with a `preview.webp`, a `style.json` (style phrase and character locks) and the character sheets. Included: `flat-vector` and `pixar-disney`.

<table>
  <tr>
    <td align="center"><img src="references/flat-vector/preview.webp" width="420" alt="Flat Vector preview"><br><b>Flat Vector</b> · <code>flat-vector</code><br><sub>flat 2D children's-book vector, pastel colours, cream background</sub></td>
    <td align="center"><img src="references/pixar-disney/preview.webp" width="420" alt="Pixar Disney 3D preview"><br><b>Pixar Disney 3D</b> · <code>pixar-disney</code><br><sub>3D animated-film render, soft lighting, textured fabrics</sub></td>
  </tr>
</table>

The character sheets for each style are shown in the [repo README](../README.md#muse-slide-styles).

```bash
python3 scripts/styles.py list                              # what is saved
python3 scripts/styles.py board --out styles_board.jpg      # one picture of all previews
python3 scripts/styles.py add --name "My Style" --images a.png b.png --character hero=hero.png
```

## Scripts

| Script | Does |
|---|---|
| `scripts/styles.py` | list, preview board, add or extend styles |
| `scripts/narrate.py` | voice `lines.txt` with `/my-voice`, or edge-tts when it is missing |
| `scripts/split_voice.py` | cut your own voice-over into ≤ 10 s scene chunks at pauses |
| `scripts/crop_sheet.py` | crop a 2×2 storyboard sheet into 4 frames at 16:9 or 9:16 |

## Requirements

`ffmpeg`, Python Pillow, an image-generation tool in the agent, and for narration either `/my-voice` (needs `gradio_client`) or `edge-tts` (`pip3 install edge-tts`, needs network).
