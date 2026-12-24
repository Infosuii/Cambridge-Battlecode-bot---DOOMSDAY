# Auto-improvement system

Plays and downloads games, finds why we lose, tries a change, tests it on real teams, uploads it if it clearly wins, and repeats. The loop itself uses **no AI tokens**, so a $20 plan is only spent on the short daily step.

## Run it

```bash
python -P agent2/auto/loop.py
```

- `python -P agent2/auto/loop.py --no-platform`: only fetches and analyses.
- `python -P agent2/auto/loop.py --once`: one cycle.
- `python -P agent2/auto/rl_cycle.py --iters 10`: one RL generation, overnight. Don't run it alongside the loop's local games.
- **Stop:** create the file `agent2/auto/STOP`. Delete it to run again.
- **Login:** the session lasts 7 days. The loop stops and writes `NEEDS_LOGIN` when it ends, and only a person can run `cambc login`.

## The cycle

1. **Fetch (`fetch.py`):** our new ranked and unranked games and a sample of top-team games, reduced to small rows in `data/games.jsonl`.
2. **Analyse (`analyse.py`):** win rates and loss causes by opponent band, measured on this band's own games. Writes `data/brief.md`.
3. **Pick a change (`loop.py`):** `data/queue.json` first, then the option most likely to fix the biggest cause.
4. **Local gate:** 344 games against `nnm4` and a noisy copy. This only stops broken bots, because local wins don't reliably predict the ladder.
5. **Paired platform test (`experiment.py`):** the candidate replays the champion's groups, with the same opponent versions, maps and sides.
6. **Decide:** uploads stay live only if the gain is at least +3 points, z at least 1.64, over at least 150 paired games. Otherwise the champion goes back.
7. **Learn:** every result goes in `data/ledger.jsonl`.

## How the analysis gets better with experience

- **Bands move with us:** opponents are grouped by rating gap, so as we climb, it's measuring what matters against stronger teams.
- **Models refit every run:** the win model and cause scales are recomputed from all recent games, not fixed by hand.
- **Causes earn trust:** each cause's chance of leading to a gain updates from past experiments, which changes what gets tried next.
- **Local tests get calibrated:** it tracks how well local gains predict platform gains.
- **Top-team comparison:** it tracks our numbers against the top 15 teams' at the same rounds.

## Safety

- It won't swap the bot within 45 minutes of a teammate changing it, and it treats a teammate's new live bot as the new champion.
- A test is thrown out if the live version changes during it.
- It keeps 10 of the 50 hourly groups for the team.
- At most 1 promotion a day.
- It rolls back if ranked results after a promotion fall clearly below expectation.
- Every platform action is in `data/actions.log`.
- While a candidate is being tested, about 5–10 minutes, ranked games play it too.

## Using the $20 plans

One account a day runs one short Claude session, using `DAILY_PROMPT.md`. Everything else runs without Claude. New code ideas from that session go into `data/queue.json`.

## RL

See `RL_PLAN.md`.
