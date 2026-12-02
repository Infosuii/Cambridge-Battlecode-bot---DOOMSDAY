"""Paired 2x2 comparison of target weights and the post-score selector."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean

root = Path(__file__).resolve().parent
def read(run, arm):
    folder = root / run
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["pairs"]) * len(plan["maps"]) * 2
    chosen = [r for r in rows if r["arm"] == arm]
    pairs = {(r["opponent"], r["map"], r["side"]): r for r in chosen}
    assert len(chosen) == len(pairs)
    return plan, pairs

runs = {
    "v109 native": ("strategy-attribution", "v108", root / "v108-baseline-preflight"),
    "Agent2 weights native": ("strategy-weight-ablation", "candidate", root / "v109-agent2-weight-ablation"),
    "v109 margin": ("selector-margin-v109-exact", "candidate", root / "selector-margin-v109-exact-build"),
    "Agent2 weights margin": ("selector-margin-agent2-dev", "candidate", root / "selector-margin-agent2"),
}
data = {name: read(run, arm) for name, (run, arm, path) in runs.items()}
sources = {
    name: {f.name: sha256(f.read_bytes()).hexdigest() for f in (path / "bots/submission/src").iterdir() if f.is_file()}
    for name, (_, _, path) in runs.items()
}
def changed(a, b):
    assert sources[a].keys() == sources[b].keys()
    return {k for k in sources[a] if sources[a][k] != sources[b][k]}

assert changed("v109 native", "Agent2 weights native") == {"nn_weights.h"}
assert changed("v109 native", "v109 margin") == {"jd_native_actor.inc"}
assert changed("Agent2 weights native", "Agent2 weights margin") == {"jd_native_actor.inc"}
assert changed("v109 margin", "Agent2 weights margin") == {"nn_weights.h"}
assert sources["v109 margin"]["jd_native_actor.inc"] == sources["Agent2 weights margin"]["jd_native_actor.inc"]

base_plan, base_rows = data["v109 native"]
for name, (plan, rows) in data.items():
    assert all(plan[k] == base_plan[k] for k in ("maps", "fuel", "rounds", "economy_metrics"))
    assert all(plan["artifacts"][k] == base_plan["artifacts"][k] for k in ("v108", "nnfinal", "nnfinal-seed7", "v92"))
    assert base_rows.keys() == {k for k in rows if k[0] != "live-v109"}
    assert all(base_rows[k]["seed"] == rows[k]["seed"] for k in base_rows)

pool = {}
direct = {}
for name, (_, rows) in data.items():
    opponents = defaultdict(list)
    for cell, row in rows.items():
        opponents[cell[0]].append(row)
    for opponent, games in sorted(opponents.items()):
        summary = {"games": len(games), "wins": sum(r["score"] == 1 for r in games),
                   "draws": sum(r["score"] == 0.5 for r in games),
                   "faults": sum(sum(r["faults"].values()) for r in games)}
        if opponent == "live-v109":
            direct[name] = summary
        else:
            pool.setdefault(name, {})[opponent] = summary

effects = defaultdict(lambda: defaultdict(list))
for cell, control in base_rows.items():
    b = control["score"]
    w = data["Agent2 weights native"][1][cell]["score"]
    s = data["v109 margin"][1][cell]["score"]
    j = data["Agent2 weights margin"][1][cell]["score"]
    family = control["family"]
    effects["Agent2 weights effect under native"][family].append(w-b)
    effects["Agent2 weights effect under margin"][family].append(j-s)
    effects["margin selector effect with v109 weights"][family].append(s-b)
    effects["margin selector effect with Agent2 weights"][family].append(j-w)
    effects["weight by selector interaction"][family].append(j-w-s+b)

def bootstrap(groups):
    values = [mean(v) for v in groups.values()]
    rng = random.Random(108)
    samples = []
    for _ in range(20000):
        weights = [rng.expovariate(1.0) for _ in values]
        samples.append(sum(x * w for x,w in zip(values,weights)) / sum(weights))
    samples.sort()
    return {"families": len(values), "delta": mean(values),
            "central_95": [samples[500], samples[19499]], "probability_positive": sum(x > 0 for x in samples) / len(samples)}

qualifies = []
for name in ("v109 margin", "Agent2 weights margin"):
    wins_diff = [r["wins"] - pool["v109 native"][o]["wins"] for o,r in pool[name].items()]
    if sum(wins_diff) >= 5 and min(wins_diff) >= -2 and direct[name]["wins"] >= 15 and not (
        direct[name]["faults"] or any(r["faults"] for r in pool[name].values())
    ):
        qualifies.append(name)

x3_runs = {
    "v109 native": ("x3-economy-calibration", "v108"),
    "Agent2 weights native": ("selector-agent2-native-x3", "candidate"),
    "v109 margin": ("selector-v109-x3-exact", "candidate"),
    "Agent2 weights margin": ("selector-agent2-x3", "candidate"),
    "CPG": ("x3-economy-calibration", "candidate"),
}
x3_data = {name: read(*run) for name, run in x3_runs.items()}
x3_plan, x3_base = x3_data["v109 native"]
x3_outcomes = {}
for name, (plan, rows) in x3_data.items():
    assert rows.keys() == x3_base.keys()
    assert all(rows[k]["seed"] == x3_base[k]["seed"] for k in rows)
    assert all(plan[k] == base_plan[k] for k in ("maps", "fuel", "rounds", "economy_metrics"))
    assert plan["artifacts"]["x3-economy"] == x3_plan["artifacts"]["x3-economy"]
    if name in data and name != "v109 native":
        assert plan["artifacts"]["candidate"] == data[name][0]["artifacts"]["candidate"]
    x3_outcomes[name] = {
        "wins": sum(r["score"] == 1 for r in rows.values()),
        "draws": sum(r["score"] == 0.5 for r in rows.values()),
        "games": len(rows),
        "faults": sum(sum(r["faults"].values()) for r in rows.values()),
    }

print(json.dumps({
    "provenance_correction": "The original v109-margin arm inherited RL1024 weights from the training worktree. These results replace that arm with a source ZIP-verified rebuild whose sole change is jd_native_actor.inc. The exact v109 binary and both Agent2 weight arms were already correct.",
    "scope": "Local development only. Both sides on 14 reused maps. Exact v109 shell, two weight headers, two final ranking rules. The alternate ranking keeps the native actor's stale-state and budget fallback. It changes the return on eligible turns to the existing ensemble margin choice.",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "precommitted_gate": json.loads((root / "selector-confirmation-gate.json").read_text()),
    "qualification": qualifies,
    "plans": {name: plan for name, (plan, _) in data.items()},
    "matchups": pool,
    "direct_vs_v109": direct,
    "paired_family_effects": {name: bootstrap(groups) for name,groups in effects.items()},
    "x3_economy_secondary_check": {
        "source_commit": (root / "x3-economy-reference/source-commit").read_text().strip(),
        "archived_wasm_sha256": json.loads((root / "x3-economy-reference/release.json").read_text())["wasm_sha256"],
        "local_sdk5_wasm_sha256": x3_plan["artifacts"]["x3-economy"],
        "scope": "Current SDK rebuild from hash-verified archived sources. Older policy with coordinated farming and banking. Local opponent, not a live ladder team.",
        "outcomes": x3_outcomes,
    },
}, indent=2))
