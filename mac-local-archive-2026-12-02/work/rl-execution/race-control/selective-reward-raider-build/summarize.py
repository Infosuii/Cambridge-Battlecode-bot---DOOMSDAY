"""Review a one-switch sparring candidate against its unchanged parent."""
from collections import defaultdict
import json
from pathlib import Path
from random import Random
from statistics import mean

race = Path(__file__).resolve().parents[1]
run = race / "selective-reward-raider-dev"
plan = json.loads((run / "plan.json").read_text())
rows = [json.loads(line) for line in (run / "games.jsonl").read_text().splitlines()]
index = {(r["arm"], r["opponent"], r["map"], r["side"]): r for r in rows}
expected = {(arm, opponent, m["file"], side) for arm, opponent in plan["pairs"]
            for m in plan["maps"] for side in ("A", "B")}
assert len(rows) == len(index) == len(expected) and index.keys() == expected
baseline = plan["baseline_arm"]
opponents = ("v109", "v92")
deep_key = "own_deep_camp_clears_300_800"
total_key = "own_camp_clears_300_800"
rng = Random(929105)


def summary(pairs, metric):
    groups = defaultdict(list)
    for a, b in pairs:
        groups[a["family"]].append(b[metric] - a[metric])
    effects = [mean(v) for v in groups.values()]
    reps = sorted(mean(rng.choices(effects, k=len(effects))) for _ in range(12000))
    return {"parent_mean": mean(a[metric] for a, _ in pairs),
            "candidate_mean": mean(b[metric] for _, b in pairs),
            "paired_delta": mean(b[metric] - a[metric] for a, b in pairs),
            "family_bootstrap_95": [reps[300], reps[11699]]}


matchups = {}
for o in opponents:
    pairs = [(index[baseline, o, m["file"], side], index["candidate", o, m["file"], side])
             for m in plan["maps"] for side in ("A", "B")]
    assert all(a["seed"] == b["seed"] and a["family"] == b["family"] for a, b in pairs)
    completed = [(a, b) for a, b in pairs if min(a["rounds"], b["rounds"]) >= 800]
    matchups[o] = {
        "games_per_arm": len(pairs), "full_territory_window_pairs": len(completed),
        "parent_wins": sum(a["score"] == 1 for a, _ in pairs),
        "candidate_wins": sum(b["score"] == 1 for _, b in pairs),
        "win_score": summary(pairs, "score"),
        "deep_camp_clears": summary(completed, deep_key),
        "total_camp_clears": summary(completed, total_key),
        "opponent_total_camp_clears": summary(completed, "opponent_camp_clears_300_800"),
    }
faults = sum(any(r["faults"].values()) for r in rows)
passes = faults == 0 and all(
    x["deep_camp_clears"]["paired_delta"] > 0 and
    x["win_score"]["paired_delta"] >= -0.10 and
    x["total_camp_clears"]["candidate_mean"] >= .90 * x["total_camp_clears"]["parent_mean"]
    for x in matchups.values()
)
report = {
    "scope": "Development screen for a sparring opponent. Both sides, official engine and normal fuel. No ladder or learning-strength claim.",
    "change": "On the otherwise exact nnfinal source, let the designated raider consider nearby completed enemy-side rewards with a small bag and no visible enemy even when the profile raid flag is off. Existing health, quiet-time and expected-enemy checks remain.",
    "metric_limit": "Deep clears are a spawn-distance proxy. Territory comparison is descriptive and includes only pairs with both games reaching round 800.",
    "screen_rule": "More deep clears against both targets, within 10 win-score percentage points of parent and at least 90 percent of its total clears against each, with zero bot faults.",
    "matches": len(rows), "bot_fault_matches": faults, "provisional_screen_passes": passes,
    "matchups": matchups, "plan": plan, "games": rows,
}
out = race.parents[2] / "outputs/rl-execution/SELECTIVE_REWARD_RAIDER_DEVELOPMENT.json"
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k:v for k,v in report.items() if k not in ("plan", "games")}, indent=2))
