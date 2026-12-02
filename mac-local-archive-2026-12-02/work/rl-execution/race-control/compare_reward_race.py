"""Compare a single CPG change against the original CPG and live v109."""
from collections import defaultdict
import json
from pathlib import Path
import random
from statistics import mean

root = Path(__file__).resolve().parent

def load(run, arm, direct=False):
    folder = root / run
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["maps"]) * len(plan["pairs"]) * 2
    selected = [r for r in rows if r["arm"] == arm and (r["opponent"] == "v108") == direct]
    by_cell = {(r["opponent"], r["map"], r["side"]): r for r in selected}
    assert len(by_cell) == len(selected)
    return plan, by_cell

variant_plan, live_variants = load("cpg-farming-variants", "v108")
_, cpg_variants = load("cpg-farming-variants", "candidate")
original_plan, cpg_exact = load("cpg-reserved-exact", "candidate")
live_exact_plan, live_exact = load("secondary-checkpoint-128", "v108")
trial_plan, trial_exact = load("cpg-reward-race-dev", "candidate")
trial_variant_plan, trial_variants = load("cpg-reward-race-variants", "candidate")
assert trial_plan["artifacts"]["candidate"] == trial_variant_plan["artifacts"]["candidate"]
assert all(trial_plan[k] == trial_variant_plan[k] for k in ("fuel", "rounds", "maps"))
trial_artifacts = {**trial_plan["artifacts"], **trial_variant_plan["artifacts"]}
trial = trial_exact | trial_variants
live = live_exact | live_variants
cpg = cpg_exact | cpg_variants
assert live.keys() == cpg.keys() == trial.keys()
assert original_plan["artifacts"]["candidate"] == variant_plan["artifacts"]["candidate"]
for opponent, sha in trial_artifacts.items():
    if opponent not in {"candidate", "v108"}:
        assert (variant_plan if "-seed" in opponent else original_plan)["artifacts"][opponent] == sha
    if opponent in live_exact_plan["artifacts"] and opponent != "candidate":
        assert live_exact_plan["artifacts"][opponent] == sha
assert trial_plan["maps"] == original_plan["maps"] == variant_plan["maps"] == live_exact_plan["maps"]
assert all(trial_plan[k] == original_plan[k] == variant_plan[k] == live_exact_plan[k] for k in ("fuel", "rounds"))
_, cpg_direct = load("cpg-reserved-exact", "candidate", direct=True)
_, trial_direct = load("cpg-reward-race-dev", "candidate", direct=True)
assert cpg_direct.keys() == trial_direct.keys()
assert all(cpg_direct[k]["seed"] == trial_direct[k]["seed"] for k in trial_direct)

arms = {"v109": live, "CPG": cpg, "CPG capture race": trial}
results = defaultdict(lambda: defaultdict(lambda: {"wins": 0, "draws": 0, "games": 0, "faults": 0}))
deltas = {name: defaultdict(list) for name in ("v109", "CPG")}
for cell in sorted(trial):
    assert len({r[cell]["seed"] for r in arms.values()}) == 1
    opponent = cell[0]
    for name, rows in arms.items():
        row = rows[cell]
        agg = results[opponent][name]
        agg["wins"] += row["score"] == 1
        agg["draws"] += row["score"] == 0.5
        agg["games"] += 1
        agg["faults"] += sum(row["faults"].values())
    for name in deltas:
        deltas[name][trial[cell]["family"]].append(trial[cell]["score"] - arms[name][cell]["score"])

def bootstrap(by_family):
    values = [mean(x) for x in by_family.values()]
    rng = random.Random(108)
    samples = []
    for _ in range(20000):
        weights = [rng.expovariate(1.0) for _ in values]
        samples.append(sum(w * v for w, v in zip(weights, values)) / sum(weights))
    samples.sort()
    return {
        "families": len(values),
        "mean_family_delta": mean(values),
        "central_95": [samples[500], samples[19499]],
        "probability_positive": sum(x > 0 for x in samples) / len(samples),
    }

report = {
    "engine": "3.0.0",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "budget": trial_plan["fuel"],
    "rounds": trial_plan["rounds"],
    "maps": trial_plan["maps"],
    "games_per_bot": len(trial),
    "scope": "Previously exercised 14-map panel, both sides. Two opponent strategies and their farming-seed variants. This measures local robustness, not ladder Elo or a held-out confirmation.",
    "capture_race_change": "Discount finished camp rewards using the visible enemy capture countdown and path distances to the camp.",
    "opponent_variants": {"nnfinal-seed7": "NOVA_SEED 1 to 7", "v92-seed19": "NOVA_SEED 1 to 19"},
    "wasm_sha256": {**trial_artifacts, "CPG": original_plan["artifacts"]["candidate"]},
    "matchups": results,
    "direct_vs_v109": {
        name: {"games": len(rows), "wins": sum(row["score"] == 1 for row in rows.values()),
               "draws": sum(row["score"] == 0.5 for row in rows.values())}
        for name, rows in {"CPG": cpg_direct, "CPG capture race": trial_direct}.items()
    },
    "capture_race_vs_reference_map_family_bootstrap": {name: bootstrap(delta) for name, delta in deltas.items()},
    "paired_scores": [
        {"opponent": cell[0], "map": cell[1], "side": cell[2], "match_seed": trial[cell]["seed"],
         **{name: rows[cell]["score"] for name, rows in arms.items()}}
        for cell in sorted(trial)
    ],
}
print(json.dumps(report, indent=2))
