"""Measure synchronized Cassi/Issac losses from engine event identities."""
from collections import Counter, defaultdict
from pathlib import Path
import json

workspace = Path(__file__).resolve().parents[1]
raw = workspace / "runs/sparring-matched-carrier-mac/control/raw"
out = workspace.parents[1] / "outputs/rl-execution/LINKED_TWIN_LOSS_AUDIT.json"
runs = json.loads((raw / "results.json").read_text())["games"]
plan = json.loads((raw / "plan.json").read_text())
assert len(runs) == 32 and all(g["returncode"] == 0 for g in runs)

all_rows = []
for run in runs:
    d = json.loads((raw / (run["directory"] + ".json")).read_text())
    m = d["match"]
    assert m["engineBuildHash"] == "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
    assert m["mapHash"] == next(x["sha256"] for x in plan["maps"] if x["file"] == run["map"])
    assert d["diagnostics"]["detailedCaptureComplete"] and not any(d["diagnostics"]["botFaults"].values())
    sides = {t: Counter() for t in ("teamA", "teamB")}
    twins = defaultdict(dict)
    for actor in d["roster"]["champions"]:
        if actor["name"] in ("Cassi", "Issac"):
            assert actor["name"] not in twins[actor["team"]]
            twins[actor["team"]][actor["name"]] = actor["id"]
    deaths = defaultdict(set)
    losses = defaultdict(int)
    for event in d["events"]:
        kind = event["kind"]
        if kind not in ("death", "gemLoss"):
            continue
        actor = event["owner"]
        for e in event["entries"]:
            t = e["timestamp"]
            key = actor["team"], t["round"], t["input"]
            if kind == "death":
                deaths[key].add(actor["id"])
            else:
                losses[key, actor["id"]] += int(e["value"])
    episodes = []
    for key, ids in deaths.items():
        team, round_no, input_id = key
        sides[team]["death_gems"] += sum(losses[key, actor] for actor in ids)
        pair = twins[team]
        if len(pair) != 2 or not set(pair.values()) <= ids:
            continue
        bags = {name: losses[key, actor] for name, actor in pair.items()}
        sides[team]["paired_death_events"] += 1
        sides[team]["paired_death_gems"] += sum(bags.values())
        sides[team]["paired_death_events_30plus"] += int(sum(bags.values()) >= 30)
        episodes.append({"team": team, "round": round_no, "input": input_id, "gems_by_body": bags})
    ours = "team" + run["side"]
    theirs = "teamB" if ours == "teamA" else "teamA"
    all_rows.append({"map": run["map"], "opponent": run["opponent"], "side": run["side"],
                     "seed": m["seed"], "outcome": m["outcome"],
                     "learner_drafted_twins": len(twins[ours]) == 2,
                     "opponent_drafted_twins": len(twins[theirs]) == 2,
                     "learner": dict(sides[ours]), "opponent_metrics": dict(sides[theirs]),
                     "episodes": episodes})
totals = {}
for role in ("learner", "opponent"):
    counters = Counter()
    for row in all_rows:
        counters.update(row[role if role == "learner" else "opponent_metrics"])
    totals[role] = {**counters, "drafted_twins_games": sum(x[role+"_drafted_twins"] for x in all_rows),
                    "games_with_30plus_twin_loss": sum(bool(x[role if role == "learner" else "opponent_metrics"].get("paired_death_events_30plus")) for x in all_rows)}
report = {
    "scope": "32 historical local engine games from the matched pilot's control batch.",
    "definition": "Both same-team twin actors have a death event on the same engine input and round. Count gem loss on those actor/input identities.",
    "limits": "Synchronized events are a linked-death proxy. The audit does not identify the initiating attack, the visibility available to either twin, or which losses earlier banking could prevent.",
    "games": len(all_rows), "totals": totals, "matches": all_rows,
}
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(totals, indent=2))
