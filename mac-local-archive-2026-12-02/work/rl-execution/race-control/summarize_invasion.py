"""Audit the territorial stress opponent before using it for bot selection."""
import collections
import json
from pathlib import Path
import statistics

root = Path(__file__).resolve().parent
run = root / "invasion-calibration"
plan = json.loads((run / "plan.json").read_text())
assert plan["territory_metrics"]
games = [json.loads(line) for line in (run / "games.jsonl").read_text().splitlines()]
assert len(games) == 2 * len(plan["maps"]) * len(plan["pairs"])

grouped = collections.defaultdict(list)
for game in games:
    assert not any(game["faults"].values()), game
    grouped[game["arm"]].append(game)
arms = {}
for arm, rows in grouped.items():
    variants = {
        name: {(r["map"], r["side"]): r for r in rows if r["opponent"] == name}
        for name in ("nnfinal", "nnfinal-invader")
    }
    original, invasion = variants.values()
    assert len(original) == len(invasion) == 2 * len(plan["maps"])
    assert original.keys() == invasion.keys()
    assert all(original[k]["seed"] == invasion[k]["seed"] for k in original)
    fields = ("opponent_deep_camp_clears_300_800", "opponent_camp_clears_300_800",
              "own_deep_camp_clears_300_800", "own_camp_clears_300_800", "gems_by_400", "score")
    arms["v109" if arm == "v108" else "CPG"] = {
        name: {"games": len(cells), "wins": sum(r["score"] == 1 for r in cells.values()),
               "draws": sum(r["score"] == 0.5 for r in cells.values()),
               **{f"mean_{field}": statistics.mean(r[field] for r in cells.values()) for field in fields}}
        for name, cells in variants.items()
    }

matches = json.loads((root.parent / "match-set3/full_review.json").read_text())["matches"]
assert len({m["replay_sha256"] for m in matches}) == len(matches)
replay_gaps = {}
for checkpoint in (200, 300, 400, 600, 800):
    for won in (False, True):
        gaps = []
        for m in matches:
            if m["our_win"] != won or m["final"]["round"] <= checkpoint:
                continue
            s = next(row["scores"] for row in reversed(m["score_curve"]) if row["round"] <= checkpoint)
            side = "AB".index(m["our_side"])
            gaps.append(s[side] - s[1-side])
        replay_gaps[f"{'wins' if won else 'losses'}_{checkpoint}"] = {
            "games_still_running": len(gaps), "behind": sum(gap < 0 for gap in gaps),
            "median_banked_gem_gap": statistics.median(gaps) if gaps else None,
        }

print(json.dumps({
    "engine": "3.0.0",
    "engine_build_sha256": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "run_plan": plan,
    "stress_variant_change": "Disable the regular enemy-side farm discount and increase HOME_AGGR from 0.8 to 1.0. The rest of the pinned nnfinal source is unchanged.",
    "deep_camp_clear": "The recorded clear event location is over 1.5 times farther from the clearing team's spawn centroid than from the other team's, using Chebyshev distance. Event location is a proxy for territorial pressure.",
    "scope": "14 reused maps, both sides, and two reference bots. The invader uses the same source lineage and model as nnfinal. These games do not estimate ladder Elo.",
    "matchups": arms,
    "replay_scope": "20 deduplicated user-provided Match Set 3 replays. Phase summaries exclude matches that had already ended. This batch is descriptive and has no verified per-replay submission identity or verified opponent pool.",
    "replay_gaps": replay_gaps,
    "paired_games": games,
}, indent=2))
