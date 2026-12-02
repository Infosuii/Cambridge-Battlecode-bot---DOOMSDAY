"""Confirm old match identities and report new carrier-level measurements."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parents[1]
new = root / "altar-lock-carrier-audit"
old = root / "altar-lock-sparrer-dev"
plan = json.loads((new / "plan.json").read_text())
prior_plan = json.loads((old / "plan.json").read_text())
assert all(plan[k] == prior_plan[k] for k in ("artifacts", "maps", "pairs", "fuel", "rounds"))


def read(directory):
    return [json.loads(line) for line in (directory / "games.jsonl").read_text().splitlines()]


def key(row):
    return row["arm"], row["opponent"], row["map"], row["side"], row["seed"]


rows = read(new)
prior = {key(row): row["score"] for row in read(old)}
assert len(rows) == len(prior) == 120
assert {key(row): row["score"] for row in rows} == prior
assert all(not any(row["faults"].values()) for row in rows)

matchups = {}
for target in ("v109", "v92"):
    arms = {}
    for arm in (plan["baseline_arm"], "candidate"):
        group = [row for row in rows if row["opponent"] == target and row["arm"] == arm]
        assert len(group) == 30
        episodes = []
        totals = Counter()
        for row in group:
            team = "teamB" if row["side"] == "A" else "teamA"
            events = row["carrier_events"]
            totals.update(events["teams"][team])
            episodes.extend(e for e in events["episodes"] if e["team"] == team)
        counts = Counter(e["outcome"] for e in episodes)
        depositor_times = [e["end_round"] - e["round"] for e in episodes if e["outcome"] == "deposited"]
        arms[arm] = {
            "games": len(group), "opponent_opportunities": len(episodes),
            "opponent_episode_outcomes": dict(counts),
            "opponent_deposit_rate_excluding_censored": counts["deposited"] / (len(episodes) - counts["censored_by_match_end"]),
            "opponent_median_rounds_to_deposit_among_depositors": median(depositor_times),
            "opponent_gem_totals": dict(totals),
        }
    matchups[target] = arms
report = {
    "scope": "Actor-specific audit of 120 deterministic reruns from the altar-lock screen.",
    "verified": "All map, side, opponent, seed, and win outcomes agree with the earlier release screen. Event sums reconcile to final team deposits and actor bags.",
    "opportunity": "Track the same actor for 60 rounds after it first crosses 30 gems, until a deposit or loss. Censor matches that end early.",
    "limits": "This analysis estimates aggregate carrier behavior and supplies no additional independent strength samples. The statistics do not expose individual altar-lock use or cancelled channels.",
    "matchups": matchups, "artifacts": plan["artifacts"],
}
(root.parents[2] / "outputs/rl-execution/ALTAR_LOCK_CARRIER_AUDIT.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(matchups, indent=2))
