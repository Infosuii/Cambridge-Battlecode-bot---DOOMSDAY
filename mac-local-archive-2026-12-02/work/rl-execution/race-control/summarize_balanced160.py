"""Verify fixed-endpoint balanced training and compare the deployed actor."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean

root = Path(__file__).resolve().parent
training = root.parent / "runs/v109-balanced160"
endpoint = root / "v109-balanced160-endpoint"
plan = json.loads((training / "plan.json").read_text())
status = json.loads((training / "status.json").read_text())
gate = json.loads((training / "development-gate.json").read_text())
assert status["stage"] == "training_complete_not_validated"
assert [x["cycle"] for x in status["completed"]] == list(range(5))
start = root / "v108-baseline-preflight/bots/submission/src"
end = endpoint / "bots/submission/src"
assert {p.name for p in start.iterdir()} == {p.name for p in end.iterdir()}
assert {p.name for p in start.iterdir() if p.read_bytes() != (end / p.name).read_bytes()} == {"nn_weights.h"}
assert sha256((end/"nn_weights.h").read_bytes()).hexdigest() == status["completed"][-1]["header_sha256"]
opponents = Counter()
keys = set()
maps = set()
for cycle in range(5):
    batch = training / f"cycle{cycle}"
    meta = json.loads((batch/"data/manifest.json").read_text())
    raw = json.loads((batch/"raw/plan.json").read_text())
    assert meta["engine_sha256"] == plan["engine_hash"]
    assert all(info["sha256"] == plan["opponents"][name] for name,info in raw["opponents"].items())
    assert sum(e["rows"] for e in meta["episodes"]) == status["completed"][cycle]["decisions"]
    for ep in meta["episodes"]:
        assert ep["key"] not in keys and ep["complete_command_producer"] and ep["status"] == "terminated"
        keys.add(ep["key"])
        maps.add(ep["map_sha256"])
        opponents[ep["opponent"]] += 1
assert len(keys) == plan["training_games"] and len(maps) == 40 and opponents == plan["games_per_opponent"]

def read(run, arm):
    folder = root / run
    plan = json.loads((folder / "plan.json").read_text())
    all_rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
    assert len(all_rows) == len(plan["pairs"]) * len(plan["maps"]) * 2
    rows = [r for r in all_rows if r["arm"] == arm]
    indexed = {(r["opponent"], r["map"], r["side"]): r for r in rows}
    assert len(indexed) == len(rows)
    return plan, indexed

dev, candidate = read("v109-balanced160-dev", "candidate")
controls_plan, other = read("strategy-attribution", "v108")
x3_plan, x3 = read("x3-economy-calibration", "v108")
for old in (controls_plan, x3_plan):
    assert all(dev[k] == old[k] for k in ("maps", "fuel", "rounds", "economy_metrics", "artifacts")
               if k != "artifacts")
    assert dev["artifacts"]["v108"] == old["artifacts"]["v108"]
assert {m["sha256"] for m in dev["maps"]}.isdisjoint(maps)
assert dev["artifacts"]["candidate"] == sha256((endpoint/"candidate.wasm").read_bytes()).hexdigest()
assert dev["artifacts"]["live-v109"] == dev["artifacts"]["v108"] == plan["starting_wasm_sha256"]
for opponent in ("nnfinal", "v92"):
    assert dev["artifacts"][opponent] == controls_plan["artifacts"][opponent]
assert dev["artifacts"]["x3-economy"] == x3_plan["artifacts"]["x3-economy"]
base = {k: row for k, row in (other | x3).items() if k[0] in {"nnfinal", "v92", "x3-economy"}}
assert base.keys() == {k for k in candidate if k[0] != "live-v109"}

result = defaultdict(Counter)
families = defaultdict(list)
for k, row in candidate.items():
    block = result[k[0]]
    block.update(games=1, candidate_wins=row["score"] == 1, candidate_draws=row["score"] == 0.5,
                 candidate_faults=sum(row["faults"].values()))
    if k in base:
        control = base[k]
        assert row["seed"] == control["seed"]
        block.update(v109_wins=control["score"] == 1, v109_draws=control["score"] == 0.5)
        families[row["family"]].append(row["score"] - control["score"])
deltas = [r["candidate_wins"] - r["v109_wins"] for o,r in result.items() if o != "live-v109"]
qualifies = sum(deltas) >= 5 and min(deltas) >= -2 and result["live-v109"]["candidate_wins"] >= 15
qualifies &= not any(r["candidate_faults"] for r in result.values())
values = [mean(v) for v in families.values()]
rng = random.Random(108)
samples = []
for _ in range(20000):
    weights = [rng.expovariate(1.0) for _ in values]
    samples.append(sum(x*w for x,w in zip(values,weights)) / sum(weights))
samples.sort()
print(json.dumps({
    "training": {"games": len(keys), "map_families": len(maps), "opponents": opponents,
                 "accepted_updates": sum(x["accepted_updates"] for x in status["completed"]),
                 "decisions": sum(x["decisions"] for x in status["completed"]),
                 "starting_header_sha256": plan["starting_header_sha256"],
                 "endpoint_header_sha256": status["completed"][-1]["header_sha256"]},
    "training_scope": plan["scope"],
    "endpoint_sha256": dev["artifacts"]["candidate"],
    "engine_build_sha256": status["engine_hash"],
    "development_plan": dev,
    "gate": gate,
    "qualifies_for_confirmation": bool(qualifies),
    "matchups": result,
    "map_family_bootstrap": {"families": len(values), "delta": mean(values),
                             "central_95": [samples[500], samples[19499]],
                             "probability_positive": sum(x > 0 for x in samples) / len(samples)},
}, indent=2))
