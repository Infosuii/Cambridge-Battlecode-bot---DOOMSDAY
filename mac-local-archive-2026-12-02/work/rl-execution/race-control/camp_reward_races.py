"""Measure transitions from camp clears to gem collection in completed games."""
from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median

workspace = Path(__file__).resolve().parents[1]
raw = workspace / "runs/sparring-matched-carrier-mac/control/raw"
out = workspace.parents[1] / "outputs/rl-execution/CAMP_REWARD_RACE_AUDIT.json"
plan = json.loads((raw / "plan.json").read_text())
runs = json.loads((raw / "results.json").read_text())["games"]
assert len(runs) == 32 and all(row["returncode"] == 0 for row in runs)


def audit(stats):
    assert stats["diagnostics"]["detailedCaptureComplete"]
    assert not any(stats["diagnostics"]["botFaults"].values())
    assert stats["match"]["engineBuildHash"] == "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
    groups = defaultdict(list)
    for event in stats["events"]:
        kind = event["kind"]
        if kind not in ("campClear", "gemCollection"):
            continue
        for item in event["entries"]:
            target = item["target"]
            if not isinstance(target, dict) or target["kind"] != "campGroup":
                continue
            if kind == "gemCollection" and int(item["value"]) <= 0:
                continue
            tick = item["timestamp"]
            groups[target["id"]].append((tick["ordinal"], tick["round"], kind,
                                        event["owner"]["team"], int(item["value"])))
    pairs = []
    unmatched = Counter()
    for group, records in groups.items():
        last_clear = None
        for _, round_no, kind, team, value in sorted(records):
            if kind == "campClear":
                if last_clear:
                    unmatched["clear_superseded"] += 1
                last_clear = round_no, team
                continue
            if last_clear is None:
                unmatched["collection_without_clear"] += 1
                continue
            clear_round, clearing_team = last_clear
            pairs.append({"group": group, "clear_round": clear_round, "collection_round": round_no,
                          "clearing_team": clearing_team, "collecting_team": team,
                          "gems": value, "elapsed_rounds": round_no - clear_round})
            last_clear = None
        if last_clear is not None:
            unmatched["clear_without_collection"] += 1
    return pairs, unmatched


def summary(pairs):
    crossed = [p for p in pairs if p["clearing_team"] != p["collecting_team"]]
    retained = [p for p in pairs if p["clearing_team"] == p["collecting_team"]]
    return {
        "linked_collections": len(pairs), "cross_team_collections": len(crossed),
        "cross_team_collected_gems": sum(p["gems"] for p in crossed),
        "cross_team_collection_share": len(crossed) / len(pairs),
        "same_team_median_rounds": median(p["elapsed_rounds"] for p in retained),
        "cross_team_median_rounds": median(p["elapsed_rounds"] for p in crossed),
        "cross_team_within_10_rounds": sum(p["elapsed_rounds"] <= 10 for p in crossed),
    }


by_opponent = defaultdict(list)
unmatched = Counter()
for run in runs:
    stats = json.loads((raw / (run["directory"] + ".json")).read_text())
    map_info = next(m for m in plan["maps"] if m["file"] == run["map"])
    assert stats["match"]["mapHash"] == map_info["sha256"]
    pairs, gaps = audit(stats)
    unmatched.update(gaps)
    by_opponent[run["opponent"]].extend(pairs)
report = {
    "scope": "32 historical local engine games from the control training batch, both sides combined.",
    "rule": "Link the first positive collection to the latest recorded clear of the same group, in engine event order.",
    "limits": ["Cross-team collection means the last clear and first positive collection have different teams. It does not establish whether a raid caused the transfer.",
               "The match stats do not expose capture countdown, visibility, route or all the positions at the clear.",
               "These are repeated events within matches. This is a mechanism audit, not an estimate of win-rate uplift."],
    "matches": len(runs), "total": summary([p for ps in by_opponent.values() for p in ps]),
    "by_opponent": {name: summary(pairs) for name, pairs in sorted(by_opponent.items())},
    "unmatched_or_superseded_events": dict(unmatched),
}
out.write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
