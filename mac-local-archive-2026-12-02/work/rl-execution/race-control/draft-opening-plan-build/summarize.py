"""Audit the single draft-planner switch on the frozen development panel."""
from collections import defaultdict
import json
from pathlib import Path
from random import Random
from statistics import mean

root = Path(__file__).resolve().parents[1]
run = root / "draft-opening-plan-dev"
plan = json.loads((run / "plan.json").read_text())
rows = [json.loads(line) for line in (run / "games.jsonl").read_text().splitlines()]
baseline = plan["baseline_arm"]
expected = {(arm, opponent, m["file"], side) for arm, opponent in plan["pairs"]
            for m in plan["maps"] for side in ("A", "B")}
index = {(r["arm"], r["opponent"], r["map"], r["side"]): r for r in rows}
assert len(index) == len(rows) == len(expected) and index.keys() == expected
opponents = ("nnfinal", "v92", "economy", "parent-mirror")
families = defaultdict(list)
matchups = {}
for opponent in opponents:
    pairs = [(index[baseline, opponent, m["file"], side],
              index["candidate", opponent, m["file"], side])
             for m in plan["maps"] for side in ("A", "B")]
    for parent, candidate in pairs:
        assert parent["family"] == candidate["family"] and parent["seed"] == candidate["seed"]
        if opponent != "parent-mirror":
            families[parent["family"]].append(candidate["score"] - parent["score"])
    early = []
    for parent, candidate in pairs:
        snapshots = [r["economy"].get("100") for r in (parent, candidate)]
        if any(s is None for s in snapshots):
            continue
        own, enemy = ("teamA", "teamB") if parent["side"] == "A" else ("teamB", "teamA")
        early.append({m: (snapshots[1][own].get(m, 0) - snapshots[1][enemy].get(m, 0))
                          - (snapshots[0][own].get(m, 0) - snapshots[0][enemy].get(m, 0))
                      for m in ("camp_gems", "earnedGold", "monsterDamageDone")})
    matchups[opponent] = {
        "games_per_arm": len(pairs),
        "parent_win_score": sum(a["score"] for a, _ in pairs),
        "candidate_win_score": sum(b["score"] for _, b in pairs),
        "paired_delta": mean(b["score"] - a["score"] for a, b in pairs),
        "early_checkpoint_pairs": len(early),
        "round_100_mean_delta_in_own_minus_enemy": {m: mean(row[m] for row in early) for m in early[0]} if early else {},
    }

rng = Random(44107)
group_scores = [mean(v) for v in families.values()]
repetitions = sorted(mean(rng.choices(group_scores, k=len(group_scores))) for _ in range(20000))
interval = [repetitions[500], repetitions[19499]]
direct = matchups["parent-mirror"]
faults = sum(any(r["faults"].values()) for r in rows)
screen_passes = (
    interval[0] > 0
    and all(matchups[o]["paired_delta"] >= -0.05 for o in opponents[:-1])
    and direct["candidate_win_score"] > direct["games_per_arm"] / 2
    and faults == 0
)
report = {
    "scope": "Exploratory development screen on the historical v109 base. No v111 or ladder inference.",
    "change": "Enable the existing draft-turn camp crew opening planner (A2_DPLAN 0 to 1). The verified v109 source and weights are otherwise byte-identical.",
    "gates": "Positive lower map-family interval against the three external styles, no individual style below minus five percentage points, direct score above half against the parent, and zero bot faults. Passing only merits consideration for a v111 test.",
    "matches": len(rows), "bot_fault_matches": faults, "per_opponent": matchups,
    "external_map_family_paired_delta": mean(group_scores),
    "external_map_family_bootstrap_95": interval,
    "development_screen_passes": screen_passes,
    "plan": plan,
    "games": rows,
}
out = root.parents[2] / "outputs/rl-execution/DRAFT_OPENING_PLAN_DEVELOPMENT.json"
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k not in ("plan", "games")}, indent=2))
