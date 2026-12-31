# Sound Forge and VFX Forge

Two Claude skills for game developers.

- **`sound-forge/`** designs layered sound effects from a description or a silent video, using real
  recordings, code-built layers, or both, and packs them for Roblox.
- **`vfx-forge/`** designs original Roblox VFX from a description or a reference clip. Effects are pure
  code (no uploads), previewed frame by frame before Studio, and handed over as an `.rbxm` for your game.

Example effects made with VFX Forge: [`demo/vfx_examples.mp4`](demo/vfx_examples.mp4).

To install a skill, zip its folder and upload it to Claude as a skill, or copy the folder to `~/.claude/skills/`.
Then just ask, for example: "make a water slash for my katana" or send a clip and say "I want an ice ult this good".

## Sound Forge

Needs Python 3.9+, `numpy` and `ffmpeg`. `sounds/` holds recipes for a real-life sound pack; hear it in
[`demo/real_life_pack_preview.mp3`](demo/real_life_pack_preview.mp3).

    python sound-forge/scripts/sfx.py find footstep wood
    python sound-forge/scripts/sfx.py pack sounds --out pack

Bundled recordings and room echoes are listed as CC0 by their sources; see the `SOURCES.csv` files in
`sound-forge/assets/`.

## License

[PolyForm Noncommercial 1.0.0](LICENSE) with an [additional permission](ADDITIONAL-PERMISSION.md):

- **Allowed:** using the effects in your games and videos, including ones that earn money.
- **Not allowed:** selling the tool or the effects themselves, for example in an asset pack.

The exception is the audio in `sound-forge/assets/`. It was made by other people, who are named in the
`SOURCES.csv` files, and it keeps its own licence (CC0).
