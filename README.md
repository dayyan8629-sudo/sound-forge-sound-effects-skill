# Sound Forge and VFX Forge

Two Claude skills for game developers.

- **`sound-forge/`** designs layered sound effects from a description or a silent video.
- **`vfx-forge/`** designs original Roblox VFX from a description or a reference clip. Effects are pure
  code (no uploads), previewed frame by frame before Studio, and handed over as an `.rbxm` for your game.

Example effects made with VFX Forge: [`demo/vfx_examples.mp4`](demo/vfx_examples.mp4).

To install a skill, zip its folder and upload it to Claude as a skill, or copy the folder to `~/.claude/skills/`.
Then just ask, for example: "make a water slash for my katana" or send a clip and say "I want an ice ult this good".
