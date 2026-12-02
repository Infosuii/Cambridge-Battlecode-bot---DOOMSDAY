"""Matched comparison of the CPG camp-assembly prototype against fixed controls."""
from collections import defaultdict
import json
from pathlib import Path
import random
from statistics import mean

root = Path(__file__).resolve().parent

def load(run, arm, include=None, exclude=()):
    folder = root / run
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["maps"]) * len(plan["pairs"]) * 2
    selected = [
        row for row in rows if row["arm"] == arm and row["opponent"] not in exclude
        and (include is None or row["opponent"] in include)
    ]
    keys = {
        (("live-v109" if row["opponent"] == "v108" else row["opponent"]), row["map"], row["side"]): row
        for row in selected
    }
    assert len(keys) == len(selected)
    return plan, keys

a_plan, assembly = load("cpg-camp-assembly-dev", "candidate")
cpg_plan, cpg_exact = load("cpg-reserved-exact", "candidate")
v_plan, cpg_variants = load("cpg-farming-variants", "candidate")
_, live_variants = load("cpg-farming-variants", "v108")
live_plan, live_exact = load("secondary-checkpoint-128", "v108")
proxy_plan, proxy_assembly = load("cpg-assembly-proxy", "candidate")
_, proxy_live = load("cpg-assembly-proxy", "v108")
proxy_cpg_plan, proxy_cpg = load("cpg-original-proxy", "candidate")

plans = [a_plan, cpg_plan, v_plan, live_plan, proxy_plan, proxy_cpg_plan]
assert all(all(plan[k] == a_plan[k] for k in ("maps", "fuel", "rounds")) for plan in plans)
assert all(plan["artifacts"]["v108"] == a_plan["artifacts"]["v108"] for plan in plans)
assert proxy_plan["artifacts"]["candidate"] == a_plan["artifacts"]["candidate"]
assert cpg_plan["artifacts"]["candidate"] == v_plan["artifacts"]["candidate"] == proxy_cpg_plan["artifacts"]["candidate"]
assert a_plan["artifacts"]["live-v109"] == a_plan["artifacts"]["v108"]
for opponent in ("nnfinal", "v92"):
    assert a_plan["artifacts"][opponent] == cpg_plan["artifacts"][opponent] == live_plan["artifacts"][opponent]
for opponent in ("nnfinal-seed7", "v92-seed19"):
    assert a_plan["artifacts"][opponent] == v_plan["artifacts"][opponent]
assert proxy_plan["artifacts"]["proxy"] == proxy_cpg_plan["artifacts"]["proxy"]

arms = {"v109": live_exact | live_variants | proxy_live, "CPG": cpg_exact | cpg_variants | proxy_cpg,
        "CPG camp assembly": assembly | proxy_assembly}
results = defaultdict(dict)
by_family = {name: defaultdict(list) for name in ("v109", "CPG")}
cells = set(arms["CPG camp assembly"])
assert cells == set(arms["CPG"])
assert set(arms["v109"]) == {cell for cell in cells if cell[0] != "live-v109"}
scores = []
for cell in sorted(cells):
    opponent, map_name, side = cell
    records = {name: rows[cell] for name, rows in arms.items() if cell in rows}
    assert len({row["seed"] for row in records.values()}) == 1
    for name, row in records.items():
        agg = results[opponent].setdefault(name, {"games": 0, "wins": 0, "draws": 0, "faults": 0})
        agg["games"] += 1
        agg["wins"] += row["score"] == 1
        agg["draws"] += row["score"] == 0.5
        agg["faults"] += sum(row["faults"].values())
    scores.append({"opponent": opponent, "map": map_name, "side": side,
                   **{name: row["score"] for name, row in records.items()}})
    if opponent in {"proxy", "live-v109"}:
        continue
    trial = records["CPG camp assembly"]
    for name, groups in by_family.items():
        groups[trial["family"]].append(trial["score"] - records[name]["score"])

def bootstrap(groups):
    values = [mean(group) for group in groups.values()]
    rng = random.Random(108)
    samples = []
    for _ in range(20000):
        weights = [rng.expovariate(1) for _ in values]
        samples.append(sum(value * weight for value, weight in zip(values, weights)) / sum(weights))
    samples.sort()
    return {"families": len(values), "mean_family_delta": mean(values),
            "central_95": [samples[500], samples[19499]],
            "probability_positive": sum(value > 0 for value in samples) / len(samples)}

print(json.dumps({
    "decision": "Local development comparison",
    "change": "Two-person camp scoring uses the path distance of the teammate actually claiming the camp, with a partial charge for staggered arrivals.",
    "scope": "Both sides on 14 reused maps. Seeded opponents are variants of two strategies. The older ladder proxy imitates pooled draft and item choices and is not an actual ladder opponent.",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "budget": a_plan["fuel"],
    "rounds": a_plan["rounds"],
    "maps": a_plan["maps"],
    "proxy_source_commit": (root / "ladder-proxy/source-commit").read_text().strip(),
    "artifacts": {**a_plan["artifacts"], "CPG": cpg_plan["artifacts"]["candidate"],
                  "proxy": proxy_plan["artifacts"]["proxy"]},
    "matchups": results,
    "four_benchmark_settings_map_family_bootstrap": {name: bootstrap(groups) for name, groups in by_family.items()},
    "paired_scores": scores,
}, indent=2))
