# muse-slide

Turns a script and character reference images into a narrated slideshow film (16:9, 1920×1080, 30 fps). Every scene runs exactly 10.000 s and has:

- **4 generated images**, made as one 2×2 storyboard sheet per scene and cropped to 16:9 (never stretched).
- **One voice-over**, made with `/my-voice` (English by default, or Khmer). If `/my-voice` is not installed, `scripts/narrate.py` uses free edge-tts voices instead.
- **Margin-safe zoom** on every image and 3 random 0.7 s transitions.

Each scene is saved as `parts/part=NN.mp4` and checked for its length and for blank edges. The parts are joined into `final.mp4` only after you approve them.

Run it with `/muse-slide <script> [reference images]`. The agent instructions are in [SKILL.md](SKILL.md).

## Requirements

`ffmpeg`, Python Pillow (cropping the sheets), an image-generation tool in the agent, and for narration either `/my-voice` (needs `gradio_client`) or `edge-tts` (`pip3 install edge-tts`, needs network).
