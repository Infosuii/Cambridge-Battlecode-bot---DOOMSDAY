# Autonomous Battlecode improvement on Linux

All work is under `improvement/`. `reference/auto/` is an unpacked, unchanged copy of the supplied archive; p144/p145 are historical patch scripts and were not executed. `rl-source/` contains a targeted export of the recent `claude/rl-env-1104` branch plus a separate SDK5 workspace. The active x1work checkout was not switched or reset.

## Start here

From `/home/om/Projects/Battlecode`:

```bash
.venv/bin/cambc --version
python improvement/arena/arena.py doctor
python improvement/arena/arena.py analyse
python improvement/arena/arena.py rl-data
# One live collection cycle, no bot changes:
python improvement/arena/arena.py once
# Continuous collection; no bot changes:
python improvement/arena/arena.py loop
# Also play bounded unranked scout games and evaluate queued candidates:
python improvement/arena/arena.py loop --platform
```

Login, if needed:

```bash
cd /home/om/Projects/Battlecode/improvement/rl-source
../../.venv/bin/cambc login
```

Stop using Ctrl-C or `touch improvement/arena/STOP` from the repository root. Delete STOP to restart. A known candidate is restored on an exception during its test; after a hard process kill, run `python improvement/arena/arena.py recover` before resuming. Unknown upload responses deliberately require reconciliation. No automatic replay of an uncertain upload/group request.

The loop needs a running Linux process and network access; it is not a scheduled cloud service. The commands are usable directly in your terminal. This chat's restricted execution environment may separately require network approval.

## Terminal reporting

Every arena run immediately prints its start, process ID and current action. Progress includes individual downloads, saved analysis, dataset counts, cycle completion and the next scheduled action time. A RUNNING heartbeat prints every 30 seconds, including during long platform calls, local builds, games and waits. Errors and normal completion are explicit. Output is flushed immediately; no special unbuffered flag is required.

If a loop was already running when this change was installed, stop it with Ctrl-C and restart it to load reporting. From the repository root:

```bash
python improvement/arena/arena.py loop
```

Check recorded process status from a second terminal:

```bash
python improvement/arena/arena.py status
```

This reports the process ID, last update age and phase; it flags absent processes or stale updates. Saved progress is in `improvement/arena/data/terminal.log`. These status checks describe process liveness, not guaranteed network progress: the current phase and request timeouts show where a run is waiting.

The local evaluation command and recovered native RL collector also have heartbeats. For any other long training/tool command, use this wrapper so its normal output stays visible and it also gets a heartbeat:

```bash
python improvement/arena/reporting.py --label "RL training" -- python /absolute/path/to/trainer.py
```

## What works

- Ranked, unranked and tournament history plus a bounded sample of top-team games. Summary files and bounded full replay samples are retained. Default collection cap: 12 new games/cycle, five full replay downloads/cycle, 5GB data budget. Seen match IDs deduplicate downloads. Finite page scans can miss older backlog after a long outage; increase fetch_pages to backfill.
- Current-engine analysis by opponent rating gap, round checkpoints and chronological confirmation. Short matches do not acquire fictitious late-round features. New engine-versioned rows are isolated from the unversioned historical archive. Ratings are snapshots at collection, not guaranteed historical ratings.
- Experiment outcomes update mechanism trust in `analysis.json`. The daily agent uses this evidence to change priorities. Statistical associations are explicitly hypotheses; a failed experiment reduces confidence in the attempted intervention, not proof that its underlying mechanism is irrelevant.
- Automatic unranked scouting: at most six groups/day, near our rating +100, alternating sides. Every group observes live quota with seven groups reserved for teammates. Both the heuristic and RL path use this same team quota and live bot; do not run competing upload loops.
- Queue entries need a local gate, exact source hash, current CLI provenance and a paired platform test. Baseline first, then candidate, with frozen opponent submissions via source-group plus the same maps/sides. Each group is journalled. Results use group-cluster bootstrap, 150+ pairs, 20+ groups, gain >=3pp and a positive 99% lower bound. Groups overlapping maps can still be correlated: family-level local confirmation remains required for a serious release. No unlimited significance peeking within a test; two tests/day, one successful promotion/day.
- Tests reject invalid/missing outcomes, failed groups, changed live selection and changed source. Upload/activation operations are not retried. Pinned selection is supported. Known rejected candidates restore the champion. A lock prevents two instances of this runner; teammates using other tools still require coordination.
- Map-separated train/validation/test summary-critic dataset. It is **not policy training data**. Imported archive rows without engine provenance are excluded from current training exports.

## Candidate workflow

1. Establish exact live source and weights. The signed-in observation in this session was v111; archived state said v109. Never infer the live source from an old saved state.
2. Copy source to a fresh `rl-source/bots/<name>/src`. Change one mechanism. Keep the champion source immutable. Include a hypothesis, replay IDs, expected effect and falsifier in the candidate note.
3. Build and compare to the verified champion and a diverse reference pool, on explicit development maps. `local.py` is a basic rejection screen, not the complete multi-opponent release confirmation protocol:

```bash
python improvement/arena/local.py --candidate /absolute/candidate/bot \
  --reference /absolute/champion/bot \
  --maps /absolute/development/map1.map26a /absolute/development/map2.map26a \
  --out /absolute/fresh/result/directory --smoke
```

For enqueueing, omit `--smoke`, supply >=20 development maps (both sides run automatically), and add `--enqueue`. A 44% local floor rejects broken/weak candidates; passing it does not prove improvement. Use multiple opponents and the existing frozen-map-family evaluation in `rl-source/tools/rl_env_1104/eval/run_eval.py` before selecting a release. Never tune on reserved maps.

4. `loop --platform` consumes `data/queue.json`. Defaults use 40 baseline +40 candidate groups. At shared quota limits this can take hours. If quota is exhausted, the process exits with its journal; partial baseline work is retained in groups.jsonl but is not automatically resumed/reused. Reconcile before rerunning to avoid wasting quota.
5. The candidate is temporarily live while collecting platform games, so ranked matches can see it. Uploading a candidate is not isolated from ranked exposure. Rejection restores the champion. Uncertain failures block further changes until recovered.
6. After promotion, compare current-version ranked outcomes against the frozen baseline panel and watch faults, compute exhaustion and score conversion. **Automatic ranked rollback is not yet implemented.** Revert using `cambc submissions activate <previous-version>` when confirmed regression appears. Do not claim overnight operation has this extra protection.

## One account per day and $20 plans

Use one chosen account for the whole London calendar day. Thu 5 Nov and Fri 6 Nov: one available account. Saturday availability was unspecified; assume no additional capacity. From Sun 8 Nov, four available accounts remain a pool: select only one per day. Pick the next day's account deliberately; do not switch accounts when the current day's allowance runs out.

The collector, statistics, scouting and tests call no paid AI API. Reserve the selected Claude/Codex session for one short evidence-driven code pass using DAILY_PROMPT.md. Then leave local jobs running. Plan price does not establish message limits or API credit, so no hard token entitlement is assumed. Leave `agent_command` empty for interactive use, or configure an already-authenticated supported local CLI as an argv array. `arena.py agent` allows one invocation/day, with one account_id recorded in account-days.json. This cannot police sessions launched outside the runner. Never store passwords or tokens in config.

## Current status and limits

- A genuine current-engine sample and full replays were downloaded; inspect data/brief.md and data/rl/manifest.json for updated counts.
- An unranked scout group was queued against a roughly +100 Elo opponent using the existing live bot.
- Candidate `arena-warmguard-1105` adds turn-boundary checks after neural warm-up stages. Final-source four-game smoke: 2/4 wins, zero recorded bot-fault events, 50 candidate compute exhaustion events. This is not strength evidence and it is **not queued or uploaded**. The final-source smoke was rebuilt and rerun.
- Current v111 source/weights were absent from the supplied files and recent exported source. The recovered native RL bot is an earlier reference, not a verified v111 replacement. Uploading a substitute now would risk reverting the bot.
- This is a functioning collection/analysis/scout/queue framework, not a claim of a ladder-proven new champion. Autonomous code invention requires the daily agent hook; no hidden hosted AI process runs between sessions.
