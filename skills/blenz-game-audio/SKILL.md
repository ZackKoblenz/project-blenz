---
name: blenz-game-audio
description: House rules for game audio - loudness targets, mixing, bus compressor and limiter, measuring levels, how often scare cues play, music mood, loop and playback hygiene, and how new sounds are picked and approved. Load it BEFORE adding, generating, replacing, normalizing, mixing or reviewing any game sound, music, ambience, footstep or scare sting, in any engine, because default habits (swapping files directly, boosting by ear, cueing scares too often, trusting placeholder gains) break these rules. Use with blenz-game-baseline. Not for audio settings menus, podcasts, video or non-game audio.
---

# Game audio

The owner's standing rules for how a game should sound and how sounds get in. A project's own
docs or the owner's direct words win over this file. Numbers are starting values that shipped in
a horror game; keep them unless the project says otherwise.

You cannot hear the mix. Measure everything, report numbers, and ask the owner to listen.

## 1. Picking sounds

- **Never swap a shipped sound directly.** Build the candidate, then put old and new side by side
  (`docs/audio_candidates/<name>_old.ogg` and `<name>_new.ogg`, a folder the engine ignores). The
  owner approves each sound one at a time on the pitch board (see the `project-blenz` skill). Only then copy it over the shipped file.
- Level changes (gain, normalization, bus effects) do not need per-sound approval.
- **Keep unused sound files** in place unless the owner says to delete them.
- New ideas go to an audition folder (dry files plus a short reel to play in the engine), outside
  the shipped mix, until the owner picks.
- Keep a sounds-wanted list (what, where it plays, mood, length) and a drop folder for team audio.
- Sources: original or synthesized sounds (a script that rebuilds them), or files whose license
  allows shipping. Record where each came from.
- Short sounds for frequent actions. A door the player opens often gets a 0.4 s latch, not a
  1.7 s rattle: the long one was "obnoxious" in playtest.

## 2. Loudness targets

- **One-shot SFX:** normalize to a gated RMS of **-22 dBFS** with a **-6 dBFS peak cap**.
  Gated RMS = 50 ms blocks within 20 dB of the loudest block, so silent tails don't count.
- **Attenuate only, never boost** in the normalizer. Skip beds, drones, music and cinematic
  stems: they keep their authored level.
- Keep loop metadata when you rewrite files (WAV `smpl` chunks). Make the script safe to re-run
  after sounds are regenerated.
- **Buses:** SFX bus gets a compressor (ratio 3:1, threshold -14 dB, attack 5 ms, release
  180 ms) so stacked machine sounds glue instead of clip. Master gets a hard limiter with a
  **-1 dB ceiling**. Check that no frame goes over full scale.
- Scares sit above the machines but never at full scale. A catch sting with +6 dB gain on top of
  a full-scale file is a bug, not a scare.
- Footsteps sit under the world. On the shipped game, with effects at 80%, the owner asked for
  footsteps and small jingles 5 to 8 dB lower than the first pass.

## 3. Measure, don't guess

- Run `python scripts/analyze_audio.py <file>` (pass `--loop` for looping audio) on every generated
  or edited sound to measure duration, peak/RMS dBFS, approximate LUFS, crest factor, clipping,
  leading/trailing silence (-60 dBFS), and loop seam jump (> -35 dBFS flags a click risk). Uses
  Python 3 stdlib for WAV; decodes OGG/MP3/FLAC automatically when `ffmpeg` is on `PATH`.
- Keep a **level table** of every sound file: peak, mean, length, every place it plays and the
  gain it plays at. Generate it with a script, never by hand.
- Before a mix pass, snapshot the table named with game version, date and commit
  (`audio_levels_v0.9.0-rc1_2026-12-16_c09e8ab.csv`) so you can compare after.
- **Re-check gains when a placeholder is replaced.** Gains tuned for a -20 dB placeholder are
  wrong for a -42 dB recording. Fix the file level, not every play site.
- Compare surfaces and beds against each other in the engine (for example snow steps vs wood
  steps, wind vs workshop bustle). A probe that records the master bus beats reading files.
- **Check where the energy is.** A sound with most of its energy below 80 Hz is silent on laptop
  speakers and most headsets. The player heard nothing from a dread loop that was 92% sub-bass.
- Test the transitions, not only the steady state: phase handoffs, crossfades, quit to menu.

## 4. Scares and pacing

- **Quieter, darker, sparser.** Random spooky cues play minutes apart, not seconds. Shipped
  values: night cues every 60 to 200 s depending on the night, hums every 90 to 220 s, calm
  stretches of 150 to 300 s in the day.
- Don't stack cues: no second cue just because the tension state changed.
- Music steps aside for big moments. Fade the score out at clock-out and when the threat wakes,
  so positional sounds lead. Use the game's tension states for music dips.
- Each threat has a sound the player learns to read (a bell, a laugh, a step pattern).

## 5. Music mood

- Cheerful music only at the start. As the game darkens, swap to worn, minor-key versions of the
  same tunes (a music box in G minor instead of the cheery loop).
- A tune heard in a story beat fades the day music out (about 2.5 s) and brings it back after
  (about 6 s).
- Preserve authored music, radios and carols. Don't "fix" an intentional cue.

## 6. Playback hygiene

- Vary repeated sounds: pitch about 4% and level about 1 dB per play. Never play the same
  footstep clip twice in a row.
- Put a 6 ms fade on loop edges to remove clicks.
- Fade hushes and ducks (about 30 dB/s). Never cut sound to silence instantly.
- Stop day beds and music from carrying into the next phase. A crossfade must not dip 20 dB in
  the middle.
- Route every sound to the right bus (SFX, Music, Scares). Sounds left on Master skip the
  compressor and ducking.

## 7. Engine traps (Godot 4)

- `AudioStreamPlayer3D.max_db` (default +3) caps volume plus distance gain. A +15 dB boost lost
  12 dB to it. Raise `max_db` when you boost, and reset it when you reuse pooled players.
- `AudioStreamPlayer3D.area_mask` defaults to 0, so an `Area3D` bus override is ignored until the
  mask matches the area's layer.
- A parked `AudioListener3D` left in a scene can steal the listener and silence all 3D sound.
  Create and free listeners on demand.
- Reset every property on a pooled player before reuse (volume, pitch, bus, max_db).

## 8. Checking audio work

- Run `python scripts/analyze_audio.py <file>` (with `--loop` for loops) on every generated or
  edited audio file, plus the project's audio test and level-table script. Quote peak, RMS,
  approximate LUFS, and clipped sample counts.
- When pitching audio options on the Project Blenz board, attach the script's `metrics` object
  directly to each option's `"metrics"` field so loudness, peak, clipping, silence, and loop
  quality appear on the option card, and surface any items from `warnings` in the pitch notes.
- Say what needs a human listen and at what volume. Never claim a sound is scary, clear or
  balanced: you can't hear it.
- Report: files changed, measured levels before and after, candidates waiting for approval.
