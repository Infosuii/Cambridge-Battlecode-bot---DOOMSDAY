This campaign uses the attached source archive and the existing checkout; no upstream mutation, ladder call, upload, or release selection occurred.

Working directory: `/home/om/Projects/Battlecode/x1work`.
Python: `/home/om/Projects/Battlecode/.venv/bin/python`.
CLI: `/home/om/Projects/Battlecode/.venv/bin/cambc` (CAMBC 4.0.0, native Linux).
Engine: 2.0.0. Compiler: official WASI SDK 33 / clang 22.1.0.

`campaign-manifest.json` records commit, CLI hash, map hashes, engine hash and concurrency. `build-manifest.json`, `extra-build-manifest.json`, `combo-build-manifest.json`, and `seed-control-build-manifest.json` record full Wasm and source hashes. The original attached archive and README are preserved here. Each run's provenance freezes its own source and runner. Seed 2 changes only the first `#define NOVA_SEED 1` to 2, preserving source line endings.

Commands executed:

```bash
../.venv/bin/python research/local-eval-20261103/campaign.py A
../.venv/bin/python research/local-eval-20261103/campaign.py B
../.venv/bin/python research/local-eval-20261103/followup.py
../.venv/bin/python research/local-eval-20261103/seed_followup.py
../.venv/bin/python research/local-eval-20261103/analyse.py
../.venv/bin/python research/local-eval-20261103/overfit.py
../.venv/bin/python research/local-eval-20261103/audit_replays.py
```

Do not rerun identical finished simulations. Orchestrators skip completed runs; to reproduce on a fresh checkout, restore the frozen `bots/eval1103_*` source directories and prebuilt `builds/*.wasm`, or build them with `cambc build BOT --release --output WASM`. The complete cell commands are in `schedule.jsonl`. Use fresh run names for any genuinely new experiment. All schedules use both A and B sides and `DZ_MAX_PARALLEL=18`, `WORKERS=18`, `--workers 18`.

Results and immutable capsules: `research/dz/runs/ce1103-*/{results.json,provenance.json,evidence.zip}`. Raw games, stdout, runner logs and native summaries: `artifacts/tmp/dz/ce1103-*`. Complete stdout/stderr per run: this directory's `logs/`. The runner returns a nonzero runtime-gate status when native fuel exhaustion is observed, even with a complete result capsule. The orchestrator keeps those measured failures and never counts them as gate passes. No failed/incomplete cells were silently dropped.

Three prior x3mf pool capsules were reused only after `tools/dz.py verify` verified their source, binary, summary and replay hashes. Their candidate, opponent, map and engine hashes match this environment. They contain 516 unique games, not newly run games.

The one 20-round atlas probe on `gen4_0145` is diagnostic only and is excluded from competitive game counts. Instrumented atlas builds are never used for strength comparisons.

Statistics: 12,000 bootstrap resamples, RNG seed 1103. Resampling unit is a whole map, retaining both sides and all common opponents in that panel. Reported intervals are exploratory percentile intervals, unadjusted for multiple comparisons. Deterministic matches are observations of fixed environments, not independent repeated trials. Seed changes are distinct robustness environments and are not pooled as independent map samples. Conditional win rates on the fixed map pool are exact; intervals describe sensitivity to map sampling, not uncertainty in the already observed deterministic result.

Tools inspected: `dz.py` (CLI usage and source), `x1_gate.sh`, `x1_eval.sh`, `bench3.sh`, `dz_compare.py`, replay extraction and fight review. `dz.py` is the native, compatible harness. Gate/eval schedules were reproduced with explicit frozen Wasms and paired controls. `bench3.sh` expects missing legacy `python/nfs`, machine config and NOVA_SEED source-rewrite paths; using it here would add incompatible machinery. `dz_compare.py` was run for all three screen candidates against x3mf; clustered analysis here replaces its unclustered standard error. The production candidates are not the scripted DZ conformance bots, so DZ-specific duel assertions would not measure their competitive strength. All 70 local benchmark maps are exact hashes already in the 86-map pool and were not redundantly simulated.
