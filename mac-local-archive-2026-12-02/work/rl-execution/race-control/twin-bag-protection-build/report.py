"""Measure whether a linked-twin retreat guard protects gems and wins."""
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys

race = Path(__file__).resolve().parents[1]
run = "twin-bag-protection-dev"
folder = race / run
report = json.loads(subprocess.check_output([sys.executable, str(race / "summarize.py"), run], text=True))
plan = json.loads((folder / "plan.json").read_text())
rows = [json.loads(line) for line in (folder / "games.jsonl").read_text().splitlines()]
assert report["games"] == len(rows) == 180
arms = defaultdict(list)
for row in rows:
    own = "team" + row["side"]
    arms[row["opponent"], row["arm"]].append(row["carrier_events"]["teams"][own])
losses = {}
for (opponent, arm), games in arms.items():
    assert len(games) == 30
    losses.setdefault(opponent, {})[arm] = {
        "matches": len(games),
        "own_death_gems": sum(x.get("death_gems", 0) for x in games),
        "own_linked_twin_death_gems": sum(x.get("linked_twin_lost_gems", 0) for x in games),
        "own_linked_loss_games": sum(x.get("linked_twin_lost_gems", 0) > 0 for x in games),
        "own_banked_gems": sum(x.get("banked", 0) for x in games),
    }
effect = report["bayesian_bootstrap_of_candidate_minus_baseline"]
stock = sum(t["pinned-v109"]["own_linked_twin_death_gems"] for t in losses.values())
candidate = sum(t["candidate"]["own_linked_twin_death_gems"] for t in losses.values())
passes = (candidate < stock and effect["central_95"][0] > 0 and
          all(x["mean_family_delta"] >= -.05 for x in report["paired_by_opponent"].values()))
output = {
    "scope": "Historical exact v109 development comparison, paired by map, opponent and side.",
    "change": "A twin below 55% health with a nearby visible threat uses the existing danger path if the allied twin carries 30+ gems and there is no imminent kill.",
    "gate": "Reduce own linked-death gem loss and improve broad match results with a positive lower interval and no style loss greater than five points.",
    "mechanism": "Both twin deaths on the same engine input identify linked events. This does not record how often the new branch executed.",
    "development_screen_passes": passes,
    "losses": losses, "evaluation": report, "plan": plan,
}
path = race.parents[2] / "outputs/rl-execution/TWIN_BAG_PROTECTION_DEVELOPMENT.json"
path.write_text(json.dumps(output, indent=2) + "\n")
print(json.dumps({"losses": losses, "matchups": [(r["arm"],r["opponent"],r["wins"]) for r in report["matchups"]],
                  "paired": effect, "pass": passes}, indent=2))
