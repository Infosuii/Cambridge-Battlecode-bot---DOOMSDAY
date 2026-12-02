"""Measure a first-death policy's effect on early deaths and match wins."""
from collections import Counter
import json
from pathlib import Path
from statistics import mean
import subprocess
import sys

race = Path(__file__).resolve().parents[1]
run = "first-death-safety-dev"
folder = race / run
result = json.loads(subprocess.check_output([sys.executable, str(race / "summarize.py"), run], text=True))
plan = json.loads((folder / "plan.json").read_text())
rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
assert len(rows) == 180 and result["games"] == len(rows)
baseline = plan["baseline_arm"]


def first_death(row):
    own = row["side"]
    opponent = "B" if own == "A" else "A"
    own_death = row["first_death_rounds"][own]
    other_death = row["first_death_rounds"][opponent]
    if own_death is None and other_death is None:
        return "none"
    if own_death == other_death:
        return "same_round"
    if own_death is not None and (other_death is None or own_death < other_death):
        return "ours_by_300" if own_death <= 300 else "ours_after_300"
    return "opponent_by_300" if other_death <= 300 else "opponent_after_300"


def gold_delta(row):
    own = row["side"]
    other = "B" if own == "A" else "A"
    at = row["economy"].get("300")
    if at is not None:
        return at["team"+own].get("earnedGold", 0) - at["team"+other].get("earnedGold", 0)


mechanism = {}
for opponent in ("nnfinal", "v86h", "economy"):
    mechanism[opponent] = {}
    for arm in (baseline, "candidate"):
        subset = [r for r in rows if r["opponent"] == opponent and r["arm"] == arm]
        assert len(subset) == 30
        counts = Counter(map(first_death, subset))
        gold = [x for r in subset if (x := gold_delta(r)) is not None]
        mechanism[opponent][arm] = {
            "first_death": counts, "wins": sum(r["score"] == 1 for r in subset),
            "round_300_relative_gold_mean": mean(gold) if gold else None,
            "round_300_gold_sample_games": len(gold),
        }
effect = result["bayesian_bootstrap_of_candidate_minus_baseline"]
per_target = result["paired_by_opponent"]
advance = (effect["central_95"][0] > 0
           and all(r["mean_family_delta"] >= -.05 for r in per_target.values())
           and sum(x["candidate"]["first_death"]["ours_by_300"] for x in mechanism.values())
               < sum(x[baseline]["first_death"]["ours_by_300"] for x in mechanism.values()))
report = {
    "scope": "Single-switch development screen on historical exact v109 source, both sides, normal fuel.",
    "change": "Enable the built-in FIRST_SAFE danger and retreat margin until the first observed allied death.",
    "motivation": "Among 18 earlier control-batch games with a uniquely earlier first death by round 300 and deaths on both teams, the team dying later won 13. This is descriptive.",
    "gate": "Positive lower family interval, no individual opponent decline greater than five points, and fewer own-first deaths through round 300.",
    "development_screen_passes": advance,
    "first_death_and_gold": mechanism, "evaluation": result, "plan": plan,
}
out = race.parents[2] / "outputs/rl-execution/FIRST_DEATH_SAFETY_DEVELOPMENT.json"
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"mechanism": mechanism, "paired": effect, "pass": advance}, indent=2))
