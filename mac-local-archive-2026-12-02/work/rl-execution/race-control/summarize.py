"""Matched results and Bayesian bootstrap over map families."""
from collections import defaultdict
from pathlib import Path
import json
import random
import statistics
import sys

root = Path(__file__).resolve().parent
baseline_file = root / "dev-cashout/games.jsonl"


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def row_key(row):
    return row["arm"], row["opponent"], row["map"], row["side"]


def checked_rows(folder, plan):
    rows = load(folder / "games.jsonl")
    maps = {m["file"]: m for m in plan["maps"]}
    expected = {(arm, opponent, name, side) for arm, opponent in plan["pairs"]
                for name in maps for side in ("A", "B")}
    index = {row_key(r): r for r in rows}
    if len(rows) != len(expected) or index.keys() != expected:
        raise ValueError(f"Incomplete or duplicate match cells in {folder}")
    for row in rows:
        if any(row["faults"].values()):
            raise ValueError(f"Bot fault in {folder}: {row_key(row)}")
        if row["score"] not in (0, .5, 1) or row["family"] != maps[row["map"]]["family"]:
            raise ValueError(f"Invalid outcome or family in {folder}: {row_key(row)}")
        if "map_sha256" in row and row["map_sha256"] != maps[row["map"]]["sha256"]:
            raise ValueError(f"Map hash mismatch in {folder}: {row_key(row)}")
        if "engine_sha256" in row and row["engine_sha256"] != plan["engine_sha256"]:
            raise ValueError(f"Engine hash mismatch in {folder}: {row_key(row)}")
    return rows


def posterior(family_effects):
    values = [statistics.mean(group) for group in family_effects.values()]
    rng = random.Random(108)
    samples = []
    for _ in range(20000):
        weights = [rng.expovariate(1.0) for _ in values]
        samples.append(sum(w * v for w, v in zip(weights, values)) / sum(weights))
    samples.sort()
    return {
        "families": len(values),
        "mean_family_delta": statistics.mean(values),
        "central_95": [samples[500], samples[19499]],
        "probability_positive": sum(s > 0 for s in samples) / len(samples),
    }


for name in sys.argv[1:]:
    folder = root / name
    plan = json.loads((folder / "plan.json").read_text())
    rows = checked_rows(folder, plan)
    panel = plan.get("panel", "provisional reserved" if plan.get("provisional_reserved") else "development")
    reference = plan.get("baseline_reference")
    baseline_arm = plan.get("baseline_arm", "v108")
    controls, reference_plan = rows, plan
    if reference or (panel == "development" and not plan.get("custom_opponents")
                     and not any(r["arm"] == baseline_arm for r in rows)):
        reference_folder = Path(reference).parent if reference else baseline_file.parent
        reference_plan = json.loads((reference_folder / "plan.json").read_text())
        controls = checked_rows(reference_folder, reference_plan)
        if reference_plan.get("baseline_arm", "v108") != baseline_arm:
            raise ValueError(f"Baseline arm mismatch in {name}")
        for field in ("fuel", "rounds", "engine_sha256"):
            if field in plan and field in reference_plan and plan[field] != reference_plan[field]:
                raise ValueError(f"{field} mismatch in {name}")
    baseline = {
        (r["opponent"], r["map"], r["side"]): r
        for r in controls
        if r["arm"] == baseline_arm
    }
    reference_maps = {m["file"]: m["sha256"] for m in reference_plan["maps"]}
    map_hashes = {m["file"]: m["sha256"] for m in plan["maps"]}
    if baseline and plan["artifacts"][baseline_arm] != reference_plan["artifacts"][baseline_arm]:
        raise ValueError(f"Baseline binary mismatch in {name}")
    aggregates = defaultdict(list)
    paired = defaultdict(list)
    primary = defaultdict(list)
    by_opponent = defaultdict(lambda: defaultdict(list))
    for row in rows:
        aggregates[(row["arm"], row["opponent"])].append(row)
        opponent, map_name = row["opponent"], row["map"]
        if row["arm"] != "candidate" or plan["artifacts"][opponent] == plan["artifacts"][baseline_arm]:
            continue
        key = opponent, map_name, row["side"]
        if key not in baseline:
            raise ValueError(f"Missing paired baseline cell in {name}: {key}")
        control = baseline[key]
        if (row["seed"] != control["seed"] or row["family"] != control["family"]
                or map_hashes[map_name] != reference_maps.get(map_name)
                or plan["artifacts"][opponent] != reference_plan["artifacts"][opponent]):
            raise ValueError(f"Paired cell identity mismatch in {name}: {key}")
        delta = row["score"] - control["score"]
        paired[row["family"]].append(delta)
        by_opponent[opponent][row["family"]].append(delta)
        if opponent.split("-", 1)[0] in {"nnfinal", "v92"}:
            primary[row["family"]].append(delta)
    report = {
        "run": name, "games": len(rows), "map_panel": panel, "baseline_arm": baseline_arm,
        "bayesian_bootstrap_of_candidate_minus_baseline": posterior(paired) if paired else None,
        "paired_by_opponent": {opponent: posterior(families) for opponent, families in by_opponent.items()},
        "primary_opponents_bayesian_bootstrap": posterior(primary) if primary else None,
        "matchups": [
            dict(arm=arm, opponent=opp, games=len(v), wins=sum(x["score"] == 1 for x in v),
                 draws=sum(x["score"] == 0.5 for x in v),
                 fuel_outs=sum(x["fuel"] for x in v),
                 fuel_outs_per_1000_rounds=1000*sum(x["fuel"] for x in v)/sum(x["rounds"] for x in v),
                 faults=sum(sum(x["faults"].values()) for x in v),
                 avg_gems_by_100=statistics.mean(x["gems_by_100"] for x in v) if "gems_by_100" in v[0] else None,
                 avg_gems_by_400=statistics.mean(x["gems_by_400"] for x in v) if "gems_by_400" in v[0] else None)
            for (arm, opp), v in aggregates.items()
        ],
    }
    if baseline_arm == "v108":
        report["bayesian_bootstrap_of_candidate_minus_v108"] = report["bayesian_bootstrap_of_candidate_minus_baseline"]
    print(json.dumps(report, indent=2))
