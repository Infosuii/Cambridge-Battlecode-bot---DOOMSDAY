# RL version of the system

Same idea: get games, turn them into training data, improve the bot, test on real teams, upload if it wins. Training runs on the local GPU and CPU, so it uses no AI tokens.

## Built and ready: `rl_cycle.py`

1. Trains on the current champion's rules (`nn_rl6.py`), against `nnm4`, its noisy copies and v92.
2. Maps we lose on the platform (from the analysis) come up three times as often.
3. Tests each checkpoint locally with noise on both sides, so it can't just memorise games.
4. Queues the best two for the paired platform test, the same test the rule changes go through.
5. Starts the next generation from the best checkpoint.

**What we know so far:** the last run reached 52.0% ±1.1 against the `nnm4` family, 54.4% on pool maps and 49.5% on fresh maps. So the main risk is learning the training maps instead of general play.

## Still to build, in order

### 1. Use real platform games as training data
Local games only teach it to beat our own bots, which is the biggest weakness.

- **Own games:** replays keep our team's logs. Add a release logger that writes the network's inputs and choice on a sample of turns, with a fuel guard. Rewards come from `matches summary`. JOHNDOE's `CLNA_RLOG` logger is the starting point.
- **Value model:** train on real-team outcomes, so the critic learns what wins against people's bots, not ours.
- **Risk:** logging costs fuel and may hit a log limit. Measure this first.

### 2. Learn from top teams' games
- Replays hold both teams' moves. `agent2/lab/p1_decode.js` and `p1_build.py` already decode them, but were last used on an older engine, so they need checking on the current one.
- Train a supervised loss towards top teams' target choices, kept small next to the RL loss. Earlier imitation gave about +4 points with fuel ignored.

### 3. Add real-team stand-ins to the training opponents
Build bots imitating the panel teams' style and add them to the league, so training faces fights more like the ladder's. Earlier look-alike bots were poor stand-ins, so check this against platform results before relying on it.

## How to run it day to day

- **Overnight:** one generation, about 1.5 hours for 10 rounds plus local tests.
- **Daytime:** the platform loop tests what's queued, about 1 hour per candidate.
- **Stop rule:** if three generations in a row fail the platform test, stop and fix the training data before spending more time.
