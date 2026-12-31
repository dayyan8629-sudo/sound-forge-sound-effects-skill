---
name: sound-forge
description: Designs layered, game-ready sound effects from a description or a silent video, using code-built layers that are timed to the frame, mixed, and measured. Use whenever the user wants a sound effect, SFX, foley, ambience, UI sound, whoosh, impact, explosion, slash, magic or reward sound, wants sound added to a silent clip, VFX or animation, or says a sound is weak, thin, harsh or too synthetic, for Roblox, Unity, Unreal, Godot or video editing. Not for composing songs, voice-over or transcription.
---

# Sound Forge

You cannot hear the result. So design by reasoning about what the moment should
feel like, build it from layers with separate jobs, and let measurements and a
spectrogram tell you what came out. Never claim that it "sounds great": report
what was measured and ask the user to listen.

Needs Python 3.9+, `numpy` and `ffmpeg`. Below, `sfx.py` means `scripts/sfx.py`
in this skill's folder. Work in a new folder for each sound, in the user's project.

## Workflow

### 1. Study the picture (only if there is a video)

    python sfx.py study clip.mp4 --out work

This prints candidate moments (sudden motion or brightness) and writes contact
sheets. Look at every sheet. Candidates are only hints: a camera cut also scores
high, and a soft landing may not. Zoom in on each moment that matters:

    python sfx.py study clip.mp4 --out work --from 1.2 --to 1.6

Every frame is shown there, so read the contact time from the frame where things
touch, not from the glow before it.

### 2. Interview briefly

Ask only what the request and the clip leave open, in one go, four questions at
most, each with a recommended answer:
- Feeling and weight: heavy, sharp, magical, cute, realistic?
- Which moment is the biggest? Everything else must be smaller than that.
- Only effects, or also a quiet background bed?
- Where will it be used, and do they have recordings or a reference sound?

If the user said "just make it", choose and state your choices.

### 3. Write a beat sheet

Write a short table in chat: time, what is seen, what is heard, size 1-10. Leave
space before the biggest moment; contrast makes a hit feel big, not volume alone.

### 4. Choose sources

If the user has recordings, measure them first:

    python sfx.py library path/to/sounds

Prefer recordings for organic things (cloth, footsteps, animals, voices, wood);
synthesis is weak there, so say so and ask for a recording if one is essential.
Synthesis is strong for energy, magic, UI, sub hits, whooshes, wind and rain.
Use only recordings the user has the right to use. CC0 is the simplest licence;
note source, author and licence for each one. Measure a reference sound to learn
its length, balance and shape, but do not put it in the mix.

### 5. Write recipe.json and render

Read `references/recipe.md` for every field and for layer patterns. Start from
the closest file in `examples/` and change it to fit the brief.

    python sfx.py render recipe.json --out out

Give each important hit layers with different jobs:

| Job | What it does | Typical range |
|---|---|---|
| Anticipation | whoosh or riser that ends on the hit | 300-6000 Hz |
| Transient | first 5-30 ms, says "contact" | 2-10 kHz |
| Body | the material and the weight | 100-800 Hz |
| Sub | felt more than heard, big hits only | 35-90 Hz |
| Tail | debris, ring, room | falling over time |

### 6. Read the report and fix

Open `out/report.json` and look at `out/spectrogram.png`. Fix what the checks
flag and re-render. A failed check is a question, not always a fault: a drone has
no onset to find. Do not loosen a check to make it pass; explain it instead.

| Heard or measured | Try |
|---|---|
| Hit is weak | quieter lead-in, 40-80 ms gap before it, stronger transient, body at 120-250 Hz |
| Thin | body layer, less highpass |
| Muddy | highpass tails at 150 Hz, shorten sub, cut reverb |
| Harsh | lowpass at 8-10 kHz, less drive |
| Too synthetic | more noise and grains, falling pitch curves, short room reverb, a real recording |
| Late or early | fix the beat time, `align: "peak"` for slow attacks |
| Layer flagged inaudible | raise it, move it to a free range, or delete it |

### 7. Deliver

For a video, put the sound on it:

    python sfx.py mux clip.mp4 out/mix.wav --out out

This writes `with_sound.mp4` and `before_after.mp4` (muted first, then with
sound). Hand over the mix (WAV, MP3, OGG), variations, stems and the recipe.
Then ask one concrete question, such as "is the hit heavy enough?". Translate the
answer with the table above, change the recipe and re-render. If the project has
a place for notes, offer to save lasting taste preferences there.

## Game notes

- Export short one-shots separately, not one long mix, so the game can trigger
  each on its own event. Set `variations` to 3-5 for sounds that repeat.
- For loops (ambience, engines) set `"loop": true` in `master`; the end is
  crossfaded into the start.
- Roblox: upload the OGG or MP3, then pick a random variation per hit and vary
  `PlaybackSpeed` between 0.95 and 1.05. Uploading needs the user's own account.
