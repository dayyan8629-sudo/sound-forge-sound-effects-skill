# Recipe format

```json
{
  "name": "fire_punch",
  "duration": 2.0,
  "seed": 1,
  "beats": {"hit": 0.45},
  "variations": 3,
  "master": {"target_lufs": -14, "measure": "momentary", "ceiling_db": -1, "drive": 1.5, "loop": false},
  "layers": [
    {"name": "whoosh", "role": "anticipation", "at": "hit-0.02", "align": "end",
     "gain_db": -9, "pan": [[0, -0.5], [0.3, 0.2]],
     "source": {"gen": "noise", "color": "pink", "dur": 0.35},
     "chain": [{"op": "bandpass", "low": [[0, 200], [0.35, 1500]], "high": [[0, 900], [0.35, 7000]]},
               {"op": "env", "points": [[0, 0], [0.3, 1], [0.35, 0]]}]}
  ]
}
```

All times are seconds. **A curve** is a number or `[[time, value], ...]`, timed
from the start of the layer.

## Layer fields
- `at`: seconds, a beat name, or beat plus offset (`"hit+0.03"`).
- `align`: which part of the layer lands on `at`: `start` (default), `onset` (where a recording clearly begins), `peak`, `end`.
  `end` counts echo too, so do not combine it with `room`, `reverb` or `delay`.
- `jitter`: in variations, delay this layer by up to this many seconds.
- `gain_db`; each layer is peak-normalized after its chain, so gains compare directly.
- `pan`: curve from -1 to 1. Keep sub and body centred.
- `duck`: `{"at": "hit", "db": 9, "release": 0.3}` lowers this layer at that time.

## Sources (`gen`)
- `noise`: `dur`, `color` = white, pink, brown
- `tone`: `dur`, `freq` curve, `wave` = sine, tri, saw, square; `voices` and `detune` (cents) thicken it
- `fm`: `dur`, `freq` curve, `ratio`, `index` curve. Falling index = bright then dull
- `modal`: struck object. `freq`, `material` = metal, glass, wood, stone; `decay` seconds
- `grains`: `dur`, `rate` curve (per second), `low`, `high` Hz, `size` seconds, `kind` = tone or noise.
  Noise = crackle and debris, tone = sparkle
- `sample`: `path` (relative to the recipe, or `bundled:name.ogg`), `start`, `dur`, `pitch_st`.
  Use `paths` with a list instead to give each variation a different take

## Chain operations (`op`), applied in order
- `env` `points`; `decay` `time` (seconds to -60 dB), `attack`
- `lowpass` / `highpass` `freq` curve; `bandpass` `low`, `high` curves
- `drive` `amount` 1-10; `tremolo` `rate`, `depth`; `crush` `bits`
- `delay` `time`, `feedback`, `mix`
- `reverb` `decay`, `mix`, `dark` (Hz where highs die)
- `room` `name` = bedroom, bathroom, stairs, hall, church, parking; `mix`. Real echoes, best for realism
- `eq` `freq`, `gain_db`, `q`; `compress` `threshold_db`, `ratio`
- `punch` `db` sharpens attacks, negative softens; `trim` `db` cuts silence at both ends
- `reverse`; `pitch` `st`; `widen` `amount` 0-1; `fade` `in`, `out`

## Master
- `measure`: `momentary` (loudest 0.4 s) for one-shots, `integrated` for clips and ambience.
- Usual targets: big hit -12 to -14 momentary, hit under 0.4 s -16 (it is too short to measure louder), UI sound -20 momentary, online video -14 integrated,
  ambience -28 integrated.

## Patterns
- **Impact**: noise transient (decay 0.03) + sine falling 160 to 45 Hz (decay 0.4)
  + driven brown noise under 500 Hz (decay 0.25) + debris grains with falling rate.
- **Whoosh**: pink noise, bandpass sweeping up then down, `align: "peak"` at closest pass.
- **Blade**: whoosh above 1.5 kHz + quiet `modal` metal with short decay.
- **Magic**: `fm` with inharmonic ratio (1.41, 2.76) + tone grains + long dark reverb.
- **Charge-up**: rising `tone` saw voices + noise with rising lowpass, `align: "end"`, then a gap.
- **Reward**: `modal` glass notes of a major chord 70 ms apart, then tone grains.
- **Rain**: noise grains at rate 300+ over pink noise bandpassed 800-9000 Hz.
- **Real object falling**: see `examples/coffee_cup_smash.json`. **Real punch**: `examples/punch_hit.json`.
