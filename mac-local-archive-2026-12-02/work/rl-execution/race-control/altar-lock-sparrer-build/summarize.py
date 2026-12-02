"""Assess a preemptive altar-lock sparrer against its unchanged parent."""
from collections import defaultdict
import json
from pathlib import Path
from random import Random
from statistics import mean

race = Path(__file__).resolve().parents[1]
run = race / "altar-lock-sparrer-dev"
plan = json.loads((run / "plan.json").read_text())
rows = [json.loads(line) for line in (run / "games.jsonl").read_text().splitlines()]
index = {(r["arm"], r["opponent"], r["map"], r["side"]): r for r in rows}
expected = {(arm, opponent, m["file"], side) for arm, opponent in plan["pairs"]
            for m in plan["maps"] for side in ("A", "B")}
assert len(rows) == len(index) == len(expected) and index.keys() == expected
baseline = plan["baseline_arm"]
rng = Random(71705)


def summarize(pairs, metric):
    groups = defaultdict(list)
    for a, b in pairs:
        groups[a["family"]].append(metric(b) - metric(a))
    means = [mean(v) for v in groups.values()]
    trials = sorted(mean(rng.choices(means, k=len(means))) for _ in range(12000))
    return {"parent_mean": mean(metric(a) for a, _ in pairs),
            "candidate_mean": mean(metric(b) for _, b in pairs),
            "paired_delta": mean(metric(b) - metric(a) for a, b in pairs),
            "family_bootstrap_95": [trials[300], trials[11699]]}


def value(row, checkpoint, metric, own=False):
    side = row["side"] if own else ("B" if row["side"] == "A" else "A")
    stats = row["economy"][checkpoint]["team" + side]
    if metric == "collected":
        return stats["camp_gems"] + stats["kill_gems"]
    return stats[metric]


matchups = {}
for opponent in ("v109", "v92"):
    pairs = [(index[baseline, opponent, m["file"], side],
              index["candidate", opponent, m["file"], side])
             for m in plan["maps"] for side in ("A", "B")]
    assert all(a["seed"] == b["seed"] and a["family"] == b["family"] for a, b in pairs)
    checkpoints = {}
    for checkpoint in ("300", "500", "800"):
        active = [(a, b) for a, b in pairs if all(checkpoint in r["economy"] for r in (a, b))]
        checkpoints[checkpoint] = {
            "pairs": len(active),
            **{metric: summarize(active, lambda r: value(r, checkpoint, metric))
               for metric in ("banked_gems", "collected", "lost_gems")},
            "own_banked_gems": summarize(active, lambda r: value(r, checkpoint, "banked_gems", own=True)),
        } if active else {"pairs": 0}
    matchups[opponent] = {
        "games_per_arm": len(pairs),
        "win_score": summarize(pairs, lambda r: r["score"]),
        "checkpoints": checkpoints,
    }

faults = sum(any(r["faults"].values()) for r in rows)
passes = faults == 0 and all(
    x["win_score"]["paired_delta"] >= -.10 and
    x["checkpoints"]["500"]["pairs"] >= 20 and
    x["checkpoints"]["500"]["banked_gems"]["paired_delta"] <= -10 and
    x["checkpoints"]["500"]["collected"]["paired_delta"] > x["checkpoints"]["500"]["banked_gems"]["paired_delta"]
    for x in matchups.values()
)
report = {
    "scope": "Development screen for a sparring opponent. Both sides, official engine and normal fuel.",
    "change": "V58_LOCKS enabled in exact nnfinal. Uses an existing preemptive lock near a visible carrier or in a late score race.",
    "screen_rule": "Within 10 win-score points of its parent, zero bot faults, and at least 10 fewer opponent banked gems by round 500 on both targets, with a smaller reduction in collection. Compare at least 20 pairs still in progress at round 500 per target.",
    "limits": "Banking and collection are aggregate signals conditional on both games surviving to each checkpoint. They cannot identify an individual lock use or tribute cancellation. The threshold screens for follow-up replay audit.",
    "matches": len(rows), "bot_fault_matches": faults, "provisional_screen_passes": passes,
    "matchups": matchups, "plan": plan, "games": rows,
}
out = race.parents[2] / "outputs/rl-execution/ALTAR_LOCK_SPARRER_DEVELOPMENT.json"
out.write_text(json.dumps(report, indent=2) + "\n")
for o, row in matchups.items():
    print(o, row["win_score"], row["checkpoints"]["500"])
print("faults", faults, "passes", passes)
