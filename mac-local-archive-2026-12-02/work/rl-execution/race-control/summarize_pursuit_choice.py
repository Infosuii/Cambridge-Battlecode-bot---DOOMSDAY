"""Paired pursuit experiment with a separate replay retention diagnostic."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import random
from statistics import mean, median

root = Path(__file__).resolve().parent

def load(name, arm):
    folder = root / name
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(s) for s in (folder / "games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["maps"]) * len(plan["pairs"]) * 2
    selected = [r for r in rows if r["arm"] == arm]
    by_key = {(r["opponent"], r["map"], r["side"]): r for r in selected}
    assert len(by_key) == len(selected)
    return plan, by_key

baseline_plan, baseline = load("strategy-attribution", "v108")
candidate_plan, candidate = load("strategy-pursuit-choice-exact", "candidate")
assert all(baseline_plan[k] == candidate_plan[k] for k in ("maps", "fuel", "rounds", "economy_metrics"))
assert all(baseline_plan["artifacts"][k] == candidate_plan["artifacts"][k] for k in ("v108", "nnfinal", "nnfinal-seed7", "v92"))
assert baseline_plan["artifacts"]["v108"] == candidate_plan["artifacts"]["live-v109"]
assert baseline.keys() == {k for k in candidate if k[0] != "live-v109"}

def gap(row, checkpoint, metric):
    a, b = ("teamA", "teamB") if row["side"] == "A" else ("teamB", "teamA")
    r = row["economy"][checkpoint]
    return r[a][metric] - r[b][metric]

results = {}
families = defaultdict(list)
for opponent in sorted({k[0] for k in candidate}):
    cells = [k for k in candidate if k[0] == opponent]
    result = {"games_per_bot": len(cells), "candidate_wins": sum(candidate[k]["score"] == 1 for k in cells),
              "candidate_draws": sum(candidate[k]["score"] == 0.5 for k in cells),
              "candidate_faults": sum(sum(candidate[k]["faults"].values()) for k in cells)}
    results[opponent] = result
    if opponent == "live-v109":
        continue
    result["v109_wins"] = sum(baseline[k]["score"] == 1 for k in cells)
    result["v109_draws"] = sum(baseline[k]["score"] == 0.5 for k in cells)
    for k in cells:
        assert baseline[k]["seed"] == candidate[k]["seed"]
        families[candidate[k]["family"]].append(candidate[k]["score"] - baseline[k]["score"])
    result["phase_changes"] = {}
    for t in ("100", "300", "500", "800"):
        complete = [k for k in cells if all(t in r[k]["economy"] for r in (baseline, candidate))]
        if complete:
            result["phase_changes"][t] = {
                "pairs_still_running": len(complete),
                "mean_delta_in_relative_metrics": {
                    m: mean(gap(candidate[k], t, m) - gap(baseline[k], t, m) for k in complete)
                    for m in ("camp_gems", "kill_gems", "banked_gems", "lost_gems", "gems", "earnedGold", "deaths")
                },
            }
values = [mean(v) for v in families.values()]
rng = random.Random(108)
samples = []
for _ in range(20000):
    weights = [rng.expovariate(1.0) for _ in values]
    samples.append(sum(w*v for w,v in zip(weights, values)) / sum(weights))
samples.sort()

replays = root.parent / "match-set3"
matches = json.loads((replays / "full_review.json").read_text())["matches"]
assert len({m["replay_sha256"] for m in matches}) == len(matches)
phase = defaultdict(list)
for m in matches:
    if m["our_win"]:
        continue
    side = "AB".index(m["our_side"])
    with gzip.open(replays / "positions" / (m["replay_sha256"] + ".positions.json.gz"), "rt") as f:
        data = json.load(f)
    assert data["replay_sha256"] == m["replay_sha256"]
    frames = {r[0]: r[1:] for r in data["frames"]}
    for t in (300, 500, 800):
        if t not in frames or m["final"]["round"] <= t:
            continue
        bank = next(r["scores"] for r in reversed(m["score_curve"]) if r["round"] <= t)
        bag = [sum(x[4] for x in frames[t] if x[1] == team) for team in (0, 1)]
        lost = [sum(x["gems"] for x in m["deaths"] if x["team"] == team and x["round"] < t) for team in (0, 1)]
        controlled = bank[side] + bag[side] - bank[1-side] - bag[1-side]
        death_gap = lost[side] - lost[1-side]
        phase[t].append((controlled, controlled + death_gap))

print(json.dumps({
    "provenance_correction": "The original pursuit build inherited the RL1024 weights from the training worktree. These results replace it with a source ZIP-verified rebuild whose sole change is bot.cpp.",
    "change": "Prefer a nearby visible camp with a short capture ETA over routine pursuit of a sighting unless the target is a visible carrier with a bag at least as large as the camp's gems.",
    "scope": "Development only. Both sides on 14 reused maps. Two reference opponent strategies plus one seeded variant, and direct games against v109. Pair only surviving games at each checkpoint.",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "plan": candidate_plan,
    "matchups": results,
    "opponent_pool_family_bootstrap": {
        "families": len(values), "mean_delta": mean(values),
        "central_95": [samples[500], samples[19499]], "probability_positive": sum(x > 0 for x in samples) / len(samples),
    },
    "replay_proxy_scope": "Pre-death observations approximate bags at risk. Adding them back is descriptive arithmetic, not a simulated intervention or a direct measurement of camp and kill acquisition. Exact submission versions and opponent identities are unverified.",
    "replay_losses": {
        t: {"games": len(rows), "behind_in_banked_plus_held": sum(x < 0 for x, y in rows),
            "behind_after_adding_observed_predeath_bags": sum(y < 0 for x, y in rows),
            "median_banked_plus_held_gap": median(x for x, y in rows),
            "median_gap_after_adding_observed_predeath_bags": median(y for x, y in rows)}
        for t, rows in phase.items()
    },
}, indent=2))
