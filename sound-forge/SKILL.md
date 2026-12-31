---
name: sound-forge
description: Designs layered, game-ready sound effects from a description or a silent video, using real recordings and code-built layers that are timed to the frame, mixed, and measured. Use whenever the user wants a sound effect, SFX, foley, ambience, UI sound, whoosh, impact, explosion, slash, magic or reward sound, wants sound added to a silent clip, VFX or animation, a whole game sound pack, or says a sound is weak, thin, harsh, fake or too synthetic, for Roblox, Unity, Unreal, Godot or video editing. Not for composing songs, voice-over or transcription.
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

First decide: **is this a real-world sound?** Everyday things (dishes, doors,
footsteps, cloth, water, wood, animals, cars) are judged against memory, and
synthesis fails that test. Build those from recordings, with no synthetic layers
beyond a quiet sub. Synthesis is right for energy, magic, UI, risers and booms.
Many game sounds want both: a recorded impact under a synthetic effect.

Find recordings, in this order:
1. The user's own: `python sfx.py library path/to/sounds` measures them.
2. The built-in search. It covers about 85 recordings bundled with this skill
   (work offline) and thousands more CC0 files online (needs access to
   raw.githubusercontent.com). Look first, then save only what fits:

       python sfx.py find footstep wood
       python sfx.py find plate sweep --max 4 --get recordings

   Search the material and action, not the object: for a cup, try plate, ceramic,
   glass, dish. Use a result named `bundled:x.ogg` directly as a path. Downloads are
   checked against the catalogue and logged with author and licence in `SOURCES.csv`.
3. If neither has it, say so and ask the user to record it on a phone.

The libraries are labelled CC0 by their collectors, and a few files may be
processed or partly synthetic. Say where a sound came from; do not promise more.

Filenames can mislead, so run `library` on what you save and choose by length,
peak time and balance. Keep processing light (trim, small pitch shifts, a
highpass, a little room): heavy processing makes real recordings sound fake.
Pitch glass down 3-5 semitones for ceramic. Use a different recording for each
bounce or piece; repeating one is the quickest way to sound artificial.

What makes built-up foley believable:
- Every layer shares one real place: the same `room` op with a similar `mix`.
- Order of events: contact, break, then pieces landing later, quieter and spread out.
- `align: "onset"` for recordings, so silence before the hit cannot make it late.
- `paths` with several takes, so each variation uses different recordings, and
  `jitter` on late pieces so they never land in the same rhythm.
- A small thud under the hit; without the floor, objects sound weightless.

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
| Too synthetic, not like real life | rebuild from recordings (step 4) rather than tuning the synthesis |
| Late or early | fix the beat time, `align: "peak"` for slow attacks |
| Layer flagged inaudible | raise it, move it to a free range, or delete it |

With a reference sound, or a trusted recording of the same event, compare shapes:

    python sfx.py compare out/mix.wav reference.wav

It lists attack, decay, brightness and balance side by side. Follow it where it
supports the brief; a match in numbers is not proof of a match by ear.

### 7. Deliver

For a video, put the sound on it:

    python sfx.py mux clip.mp4 out/mix.wav --out out

This writes `with_sound.mp4` and `before_after.mp4` (muted first, then with
sound). Hand over the mix (WAV, MP3, OGG), variations, stems and the recipe.
Then ask one concrete question, such as "is the hit heavy enough?". Translate the
answer with the table above, change the recipe and re-render. If the project has
a place for notes, offer to save lasting taste preferences there.

## Game packs

For several sounds, or any Roblox game, put the recipes in one folder and run:

    python sfx.py pack recipes --out pack

It makes `upload/` (every take as OGG, with starting silence trimmed so the game does not
sound late), `preview.mp3` (all sounds in a row, good for a phone), `LIST.txt`
(times in the preview, hit offsets, failed checks) and `SoundBank.lua`. Add
`--mono` for sounds placed in the 3D world. Send the preview and list first.

- Set `variations` to 3-5 for sounds that repeat, 1-2 for rare ones.
- Agree the main hit first, then build the rest from similar layers, room and
  loudness so the pack sounds like one game.
- Loops: set `"loop": true` in `master`; the end is crossfaded into the start.
- Roblox: the user uploads the OGG files from their own account and pastes the IDs
  back in file order. Fill them into `SoundBank.lua`, which plays a random take,
  never the same twice in a row. Then `SoundBank.play("name", part)`.
- When a hit offset is not near 0, start the sound that much before the hit.
