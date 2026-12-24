You're running the daily step of the Battlecode auto-improvement system. Tokens are limited: spend as few as you can.

Rules:
- Read only `agent2/auto/data/brief.md` and the last 30 lines of `agent2/auto/data/actions.log`. Don't read `games.jsonl`, `bot.cpp` in full or any large log. Use grep and read short ranges.
- Don't spawn agents. Don't run games yourself; the loop does that.
- Never submit or change the live version by hand. Never put credentials in files.

Do this:
1. If `agent2/auto/NEEDS_LOGIN` exists, or the loop isn't running, say so and stop.
2. Find the biggest loss cause in the brief that the option list in `loop.py` has already failed to fix.
3. Write one new code option for it: a new cfg bit in `agent2/lab/e128_stack.py`, about 30 lines at most. Build it once to check that it compiles.
4. Add it to `agent2/auto/data/queue.json` with `name`, `weights`, `s3`, `s4`, `s5`, `clfs`, `causes` and `label`.
5. Report in under 10 lines: rating and rank, what was tested, what was promoted, what you added.

Stop after one new option.
