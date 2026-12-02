"""Report source differences, paired economy traces and the weight-only intervention."""
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
from statistics import mean, median

root = Path(__file__).resolve().parent
workspace = root.parent

def load(run, arm):
    folder = root / run
    plan = json.loads((folder / "plan.json").read_text())
    rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
    assert len(rows) == 2 * len(plan["maps"]) * len(plan["pairs"])
    selected = [r for r in rows if r["arm"] == arm]
    records = {(r["opponent"], r["map"], r["side"]): r for r in selected}
    assert len(records) == len(selected)
    return plan, records

base_plan, base = load("strategy-attribution", "v108")
_, cpg = load("strategy-attribution", "candidate")
test_plan, trial = load("strategy-weight-ablation", "candidate")
assert all(test_plan[k] == base_plan[k] for k in ("maps", "fuel", "rounds", "economy_metrics"))
assert base.keys() == cpg.keys() == {k for k in trial if k[0] != "live-v109"}
assert all(test_plan["artifacts"][k] == base_plan["artifacts"][k] for k in ("v108", "nnfinal", "nnfinal-seed7", "v92"))
assert test_plan["artifacts"]["live-v109"] == base_plan["artifacts"]["v108"]
for run in ("cpg-farming-variants", "secondary-checkpoint-128"):
    _, previous = load(run, "v108")
    for cell in base.keys() & previous.keys():
        assert all(base[cell][k] == previous[cell][k] for k in ("seed", "score"))

def team_delta(row, checkpoint, metric):
    snapshot = row["economy"][checkpoint]
    ours = "team" + row["side"]
    other = "teamB" if ours == "teamA" else "teamA"
    return snapshot[ours][metric] - snapshot[other][metric]

results = {}
for opponent in sorted({k[0] for k in trial}):
    cells = [k for k in trial if k[0] == opponent]
    arms = {"weight swap": trial} if opponent == "live-v109" else {"v109": base, "CPG": cpg, "weight swap": trial}
    for cell in cells:
        assert len({rows[cell]["seed"] for rows in arms.values()}) == 1
    outcomes = {
        name: {
            "games": len(cells), "wins": sum(rows[k]["score"] == 1 for k in cells),
            "draws": sum(rows[k]["score"] == 0.5 for k in cells),
            "faults": sum(sum(rows[k]["faults"].values()) for k in cells),
        } for name, rows in arms.items()
    }
    checkpoint_data = {}
    for checkpoint in ("100", "300", "500", "800"):
        pairs = [k for k in cells if all(checkpoint in rows[k]["economy"] for rows in arms.values())]
        if not pairs:
            continue
        fields = ("camp_gems", "kill_gems", "banked_gems", "lost_gems", "gems", "earnedGold", "spentGold",
                  "monsterDamageDone", "deaths")
        checkpoint_data[checkpoint] = {
            "complete_pairs": len(pairs),
            "mean_own_minus_opponent": {
                name: {m: mean(team_delta(rows[k], checkpoint, m) for k in pairs) for m in fields}
                for name, rows in arms.items()
            },
        }
    results[opponent] = {"outcomes": outcomes, "checkpoints": checkpoint_data}

sources = {
    name: path / "bots/submission/src"
    for name, path in {"v109": root / "v108-baseline-preflight", "nnfinal": root / "nnfinal",
                       "weight swap": root / "v109-agent2-weight-ablation"}.items()
}
hashes = {name: {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in src.iterdir() if p.is_file()} for name, src in sources.items()}
assert hashes["v109"].keys() == hashes["weight swap"].keys()
assert [k for k in hashes["v109"] if hashes["v109"][k] != hashes["weight swap"][k]] == ["nn_weights.h"]
assert hashes["nnfinal"]["nn_weights.h"] == hashes["weight swap"]["nn_weights.h"]
assert hashes["v109"]["nn_weights.h"] == "6661d16ace9971334ba646993729560f77bec507d4191e7527201f3e2ab21862"
pattern = r"inline constexpr (\w+)\s+(\w+)(\[[^\]]*\])?\s*=\s*([^;]+);"
def weight_declarations(src):
    return {name: (typ, dim, re.sub(r"\s+", "", val))
            for typ,name,dim,val in re.findall(pattern, (src/"nn_weights.h").read_text())}
v109_weights, nnfinal_weights = (weight_declarations(sources[n]) for n in ("v109", "nnfinal"))
assert v109_weights.keys() == nnfinal_weights.keys()
weight_diff = sorted(k for k in v109_weights if v109_weights[k] != nnfinal_weights[k])

replay = json.loads((workspace / "match-set3/full_review.json").read_text())["matches"]
assert len({m["replay_sha256"] for m in replay}) == len(replay)
replay_gaps = defaultdict(list)
for m in replay:
    path = workspace / "match-set3/positions" / (m["replay_sha256"] + ".positions.json.gz")
    with gzip.open(path, "rt") as f:
        data = json.load(f)
    assert data["replay_sha256"] == m["replay_sha256"]
    frames = {f[0]: f[1:] for f in data["frames"]}
    side = "AB".index(m["our_side"])
    for checkpoint in (100, 300, 500, 800):
        if m["final"]["round"] <= checkpoint or checkpoint not in frames:
            continue
        score = next(row["scores"] for row in reversed(m["score_curve"]) if row["round"] <= checkpoint)
        held = [sum(x[4] for x in frames[checkpoint] if x[1] == team) for team in (0, 1)]
        banked = score[side] - score[1-side]
        total = banked + held[side] - held[1-side]
        replay_gaps[f"{'wins' if m['our_win'] else 'losses'}_{checkpoint}"].append((banked, total))

print(json.dumps({
    "scope": "14 reused development maps, both sides. The variants of nnfinal share a policy lineage. The controlled swap tests the weight header in the v109 shell only.",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "plans": {"attribution": base_plan, "weight swap": test_plan},
    "v109_nnfinal_source_overlap": {
        "identical_files": sorted(k for k in hashes["v109"].keys() & hashes["nnfinal"].keys()
                                  if hashes["v109"][k] == hashes["nnfinal"][k]),
        "different_files": sorted(k for k in hashes["v109"].keys() & hashes["nnfinal"].keys()
                                  if hashes["v109"][k] != hashes["nnfinal"][k]),
        "weight_headers_sha256": {n: s["nn_weights.h"] for n, s in hashes.items()},
        "differing_weight_declarations": weight_diff,
    },
    "paired_matchups": results,
    "live_replay_scope": "User-provided Match Set 3, with unknown exact per-replay version and opponent identity. Controlled gems means banked plus currently held. Phase summaries exclude games that had ended.",
    "live_replay_gaps": {
        k: {"games": len(v), "banked_behind": sum(b < 0 for b, _ in v), "controlled_behind": sum(c < 0 for _, c in v),
            "median_banked_gap": median(b for b, _ in v), "median_controlled_gap": median(c for _, c in v),
            "banked_behind_but_controlled_ahead_or_tied": sum(b < 0 <= c for b, c in v)}
        for k, v in sorted(replay_gaps.items())
    },
}, indent=2))
