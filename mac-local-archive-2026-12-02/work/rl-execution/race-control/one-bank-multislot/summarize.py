"""Summarize one bank-trip decision per run, grouping uncertainty by map family."""
from collections import Counter
import json
from pathlib import Path
from random import Random
from statistics import mean

root = Path(__file__).resolve().parent
output = root.parents[3] / "outputs/rl-execution/BANK_VS_FARM_SLOT_EXPANSION.json"
metrics = ("win_score", "issuer_banked_next40", "team_banked_next40",
           "issuer_lost_next40", "team_collected_next40")


def load_pairs(directory, expected_slot):
    plan = json.loads((directory / "plan.json").read_text())
    rows = [json.loads(line) for line in (directory / "pairs.jsonl").read_text().splitlines()]
    expected = {(m["file"], opponent, side) for m in plan["maps"]
                for opponent in ("nnfinal", "v92", "x3-economy") for side in ("A", "B")}
    assert len(rows) == len(expected) == 48
    assert {(r["map"], r["opponent"], r["side"]) for r in rows} == expected
    for row in rows:
        marker = row.pop("trigger")
        row["champion_slot"] = expected_slot
        row["trigger"] = dict(zip(("round", "champion_id", "bag", "ally_score", "enemy_score",
                                   "x", "y", "altar_steps", "target_group"), map(int, marker[1:]),
                                  strict=True)) if marker else None
    return plan, rows


def delta(row, metric):
    return row["alternate"][metric] - row["control"][metric]


def family_interval(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row["family"], []).append(delta(row, "win_score"))
    groups = list(grouped.values())
    if len(groups) < 2:
        return None
    rng = Random(638513)
    scores = sorted(mean(score for group in rng.choices(groups, k=len(groups)) for score in group)
                    for _ in range(10000))
    return [scores[250], scores[9749]]


def summarize(rows):
    eligible = [r for r in rows if r["trigger"] is not None]
    placebo = [r["placebo_v109"] for r in rows if "placebo_v109" in r]
    changes = Counter(delta(row, "win_score") for row in eligible)
    return {
        "pairs": len(rows), "eligible": len(eligible),
        "eligible_map_families": len({r["family"] for r in eligible}),
        "bank_started": sum(r["alternate_bank_started"] for r in eligible),
        "control_win_score": sum(r["control"]["win_score"] for r in eligible),
        "alternate_win_score": sum(r["alternate"]["win_score"] for r in eligible),
        "outcome_improved_pairs": sum(n for d, n in changes.items() if d > 0),
        "outcome_worsened_pairs": sum(n for d, n in changes.items() if d < 0),
        "outcome_unchanged_pairs": changes[0],
        "mean_alternate_minus_control": {m: mean(delta(r, m) for r in eligible) if eligible else None
                                         for m in metrics},
        "paired_win_score_difference_family_bootstrap_95": family_interval(eligible),
        "placebo": {"pairs": len(placebo),
                    "matching_outcomes": sum(r["outcome"] == r["probe_outcome"] for r in placebo),
                    "matching_event_prefix": sum(r["pretrigger_events_match"] for r in placebo)},
    }


plans, rows = {}, []
for slot in (1, 2):
    plan, slot_rows = load_pairs(root / f"slot-{slot}", slot)
    assert plan["champion_slot"] == slot
    plans[f"slot_{slot}"] = plan
    rows.extend(slot_rows)
assert plans["slot_1"]["maps"] == plans["slot_2"]["maps"]
prior_plan, prior_rows = load_pairs(root.parent / "one-bank-trip", 0)
assert not ({m["family"] for m in prior_plan["maps"]} &
            {m["family"] for m in plans["slot_1"]["maps"]})
scenarios = {(r["map"], r["opponent"], r["side"], r["seed"]) for r in rows if r["trigger"]}
report = {
    "scope": "Development experiment on pinned v109, with separate slot 1 and 2 interventions on eight new training map families.",
    "limits": [
        "Same-code arms differ by one flag byte in WebAssembly data and match recorded events through the round preceding the trigger.",
        "Two slots on the same map, opponent, side, and seed share an underlying scenario. The family bootstrap groups both slots and both sides.",
        "The slot-zero pilot used different maps, so its eligibility rate is descriptive and cannot isolate a slot effect.",
        "The treatment is a one-time bank trip offer. Near-term banked gems are diagnostic. Match outcome is the strength measure.",
        "The probe adds instrumentation to historical v109. Any learned rule would require new v111 data and a separate held-out evaluation.",
    ],
    "combined": summarize(rows),
    "unique_eligible_scenarios": len(scenarios),
    "per_slot": {f"slot_{s}": summarize([r for r in rows if r["champion_slot"] == s]) for s in (1, 2)},
    "per_opponent": {o: summarize([r for r in rows if r["opponent"] == o])
                     for o in ("nnfinal", "v92", "x3-economy")},
    "prior_slot_zero": summarize(prior_rows),
    "plans": plans,
    "pairs": rows,
}
output.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k not in ("plans", "pairs")}, indent=2))
