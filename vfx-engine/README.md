# VFX Engine for Roblox

Seven stylised effects drawn entirely by code with Parts and Beams. No textures, meshes or uploads.

`GraveRise` · `VoidBeam` · `SmokeBloom` · `EclipseDragon` · `KoiLeap` · `ToonBoom` · `StarWarp`

## Try it
Open `VFXEngine.rbxl` in Roblox Studio and press Play. Buttons or keys 1-7 pick an effect, 8 plays all.

## Use it in your game
Drag `VFXEngine.rbxm` into ReplicatedStorage, then in a **LocalScript**:

```lua
local VFX = require(game.ReplicatedStorage.VFXEngine)
local fx = VFX.Play("ToonBoom", CFrame.new(0, 0, 0), { Scale = 0.6 })
fx:Stop()
```

The CFrame is the point on the ground. To show an effect to everyone, fire a RemoteEvent from the server
and call `VFX.Play` in each client's LocalScript. Effects are visual only: do damage on the server.

| Option | Meaning |
| --- | --- |
| `Scale`, `Speed` | size and playback speed, default 1 |
| `Loop`, `OnFinished`, `Parent` | repeat, callback, where the parts go |
| `Length` | VoidBeam: beam length along +X |
| `Distance`, `Actor` | StarWarp: jump distance; `Actor = false` hides the robot |

The dragon and the koi are drawn side-on, so they look best seen from the effect's +Z side.

## Add your own
Put a ModuleScript in `VFXEngine/Effects` that returns `{ Duration = 2, Draw = function(c, t, options) end }`.
`Draw` runs every frame and draws the whole picture for time `t` using `c:Ball`, `c:Puff`, `c:Ribbon`,
`c:Ring`, `c:Line`, `c:Sparkle` and the others in `Canvas.luau`. The canvas reuses its instances.

## Tools
`tools/build.luau` rebuilds the .rbxl and .rbxm from `src/` with [Lune](https://github.com/lune-org/lune).
`tools/simulate.luau` and `tools/render.js` run the engine outside Roblox; they made `preview.mp4`.
