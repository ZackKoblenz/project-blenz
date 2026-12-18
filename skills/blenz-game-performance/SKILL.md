---
name: blenz-game-performance
description: House rules for game performance - frame-time budgets (60 fps / 120 fps, P95/P99 and 1% lows), draw-call and GPU/CPU/VRAM/RAM budgets, shader compilation stutter checks, asset streaming and GC spike checks, and before/after A/B performance comparisons pitched on Project Blenz. Load it BEFORE profiling, optimizing, tuning rendering/LOD/lighting/physics/streaming settings, or trading visuals for speed, in any engine, because default habits (judging by average FPS, skipping cold shader passes, silently degrading visuals) break these rules. Use with blenz-game-baseline. Not for non-game web or backend benchmarking.
---

# Game performance

The owner's standing rules for keeping games smooth and measuring optimization work. A project's
own docs or the owner's direct words win over this file. Numbers below are starting budgets for a
mid-tier PC / Steam Deck target; adjust them when the project specifies another platform or target.

Measure first, optimize second. Never guess where time went, and never trade away visuals without
pitching the tradeoff.

## 1. Frame-time budgets

Judge performance in **milliseconds per frame**, not average FPS. FPS is nonlinear and hides
stutters.

- **60 fps target:** **16.67 ms** hard frame budget. Aim for **<= 13 ms** average to keep headroom
  for combat, VFX and physics spikes.
- **120 fps target:** **8.33 ms** hard frame budget. Aim for **<= 6.5 ms** average.
- **1% lows / P99:** P99 frame time is the primary gate. It must stay at or under the frame budget
  (`<= 16.67 ms` for 60 fps, `<= 8.33 ms` for 120 fps). A single 40 ms hitch feels worse than a
  steady 55 fps.
- **Regression gate:** flag any change that raises **P99 frame time by more than 5%** or breaches
  any active budget.

## 2. Draw-call, CPU, GPU, VRAM and RAM budgets

Identify whether the frame is **CPU-bound** or **GPU-bound** before editing anything. Optimizing
shaders when the CPU is stalled on draw calls or script ticks wastes time.

- **Draw calls:** **<= 1500** per frame on desktop 3D (`<= 300` on mobile or WebGL). Use static
  batching, instancing (`MultiMesh`, GPU instancing) and material sharing before cutting scene
  detail.
- **CPU vs GPU time:** record both separately so the bottleneck is explicit in every report.
- **VRAM:** **<= 2048 MB** peak (2 GB baseline for broad PC/handheld reach; raise only when the
  project's min-spec allows it). Compress textures (BC7/ASTC/ETC2) and enable mipmaps.
- **RAM:** **<= 4096 MB** working set. Reload a level 3-5 times and check that memory returns to
  baseline; monotonic growth is a leak.

## 3. Shader compilation stutter checks

Warm runs hide first-time pipeline stutters that players hit on their first playthrough.

- **Cold-cache pass:** clear the engine and driver shader cache before at least one capture pass.
- **Precache and warmup:** warm up materials, VFX particles, light types and shadow cascades during
  loading (PSO precaching or an off-screen warmup frame) so spawning an enemy or effect mid-run
  does not hitch.
- **Gate:** any first-encounter frame spike above **2x the target frame budget** counts as a shader
  or pipeline stutter and must be logged and fixed.

## 4. Asset streaming and GC spike checks

- **No synchronous loads in gameplay:** preload level assets at scene entry or stream asynchronously
  off the main thread. Never decode large textures, audio or meshes on a gameplay frame.
- **Zero per-frame allocations in hot loops:** avoid allocating temporary lists, strings, closures
  or structs inside `Update` / `_process` / `_physics_process` / render callbacks. Pool frequently
  spawned objects (projectiles, particles, audio players).
- **Sawtooth check:** periodic spikes every few seconds usually point to garbage collection or
  asset unloads. Verify with allocation and GC counters.
- **Scene hygiene:** disable shadow casting on tiny props, set mesh LODs and cull distances, and
  keep collision shapes simple.

## 5. Before/after A/B comparisons

Compare apples to apples. Every optimization pass needs a repeatable baseline and candidate capture:

- Same scene, deterministic camera path or replay, same resolution, same quality preset, same
  power mode. State whether the shader cache was warm or cold.
- Capture at least 300 frames (5 seconds at 60 fps) after warmup for steady-state runs.
- Run `scripts/perf_compare.py` (resolve relative to this skill's directory) on baseline and
  candidate JSON or CSV telemetry:

  ```bash
  python "<skill_dir>/scripts/perf_compare.py" baseline.json candidate.json \
    --target-fps 60 --max-draw-calls 1500 --max-vram-mb 2048
  ```

- The script computes deltas, checks budgets, flags `>5%` P99 regressions and budget breaches, and
  emits JSON with `metrics` and `warnings` formatted for Project Blenz pitch options.

## 6. Pitching tradeoffs on Project Blenz

- **Pure wins** (batching, culling, pooling, leak fixes, shader warmup) with zero visible or
  gameplay change do not need approval. Ship them and report the before/after numbers.
- **Visual or feel tradeoffs** (lower shadow resolution, shorter draw distance, aggressive LODs,
  fewer particles, lower texture resolution) must **never** be swapped in silently.
- Capture same-camera before/after screenshots or clips, attach the `metrics` and `warnings` from
  `perf_compare.py` to each option, mark the current build `"current": true`, and pitch both on the
  pitch board (see the `project-blenz` skill). Apply the change only after the owner decides.

## 7. Checking performance work

- Report exact baseline vs candidate numbers: avg ms, P95 ms, P99 ms (1% low), draw calls, VRAM MB
  and RAM MB, plus pass/fail status against budgets.
- State the test machine or GPU, resolution, scene and warm/cold shader-cache state.
- Call out any remaining warnings or regressions explicitly; never hide a P99 spike behind an
  improved average.
