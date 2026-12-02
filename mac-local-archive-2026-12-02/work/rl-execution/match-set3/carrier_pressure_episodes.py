"""Nominate training scenarios from deduplicated historical ladder replays."""
from bisect import bisect_right
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import gzip
import json

root = Path(__file__).resolve().parent
output_dir = root.parents[2] / "outputs/rl-execution"
replays = root / "positions"
source = replays / "extraction.json"
summaries = {m["replay_sha256"]: m for m in json.loads(source.read_text())["matches"]}
map_manifest = output_dir / "EVALUATION_MAP_MANIFEST.json"
training = {m["file"]: m for m in json.loads(map_manifest.read_text())["maps"] if m["split"] == "training"}
horizon = 15
counts = defaultdict(Counter)
episodes = []
read_matches = set()


def distance(a, b):
    return max(abs(a[2] - b[2]), abs(a[3] - b[3]))


for path in sorted(replays.glob("*.positions.json.gz")):
    with gzip.open(path, "rt") as stream:
        match = json.load(stream)
    replay = match["replay_sha256"]
    assert replay not in read_matches and len(match["map"]) == 1
    read_matches.add(replay)
    summary = summaries[replay]
    assert match["map"] == summary["map_exact_matches"]
    map_name = match["map"][0]
    own = "AB".index(summary["our_side"])
    deaths = defaultdict(list)
    for d in summary["deaths"]:
        deaths[d["id"]].append(d["round"])
    bank_rounds = sorted({s["round"] for s in summary["submissions"] if s["team"] == own})
    frames = {f[0]: f[1:] for f in match["frames"]}
    last = {}
    for round_no, frame in frames.items():
        if round_no < 100 or round_no + horizon > summary["final"]["round"] or round_no % 3:
            continue
        enemies = [c for c in frame if c[1] != own]
        if not enemies:
            continue
        for actor in frame:
            champion, team, _, _, bag = actor
            if team != own or bag < 30 or round_no < last.get(champion, -100) + horizon:
                continue
            nearest = min(distance(actor, enemy) for enemy in enemies)
            if nearest > 8:
                continue
            last[champion] = round_no
            band = "near_0_to_5" if nearest <= 5 else "farther_6_to_8"
            dates = deaths[champion]
            event_index = bisect_right(dates, round_no)
            death = dates[event_index] if event_index < len(dates) else None
            bank_index = bisect_right(bank_rounds, round_no)
            team_bank = bank_rounds[bank_index] if bank_index < len(bank_rounds) else None
            died = death is not None and death <= round_no + horizon
            banked = team_bank is not None and team_bank <= round_no + horizon
            counts[map_name][band] += 1
            counts[map_name]["near_deaths"] += int(died and band == "near_0_to_5")
            episodes.append(dict(replay=replay, map=map_name, round=round_no, champion_id=champion,
                                 bag=bag, nearest_enemy_tiles=nearest, pressure_band=band,
                                 body_death_in_window=died, team_deposit_in_window=banked))

assert read_matches == summaries.keys() and len(read_matches) == 20
totals = {}
for band in ("near_0_to_5", "farther_6_to_8"):
    rows = [r for r in episodes if r["pressure_band"] == band]
    totals[band] = {
        "episodes": len(rows), "replays": len({r["replay"] for r in rows}),
        "carrier_deaths": sum(r["body_death_in_window"] for r in rows),
        "team_deposits": sum(r["team_deposit_in_window"] for r in rows),
    }
ranked = sorted((m for m in counts if m in training),
                key=lambda m: (-counts[m]["near_deaths"], -counts[m]["near_0_to_5"], m))
fixtures = [{**{key: training[m][key] for key in ("file", "sha256", "family", "split")},
             "observed_in_ladder_batch": True, "observed": dict(counts[m])}
            for m in ranked if counts[m]["near_0_to_5"]]
report = {
    "scope": "Descriptive scenario selection from 20 deduplicated historical ladder replays.",
    "episode_rule": "On rounds divisible by three after round 100, an own body has at least 30 gems and an enemy within eight Chebyshev tiles. Wait 15 rounds before sampling that body again and require the match to have at least 15 rounds remaining.",
    "limits": ["Distances use full replay positions. They do not prove the enemy was visible, moving toward an altar, or able to reach the carrier.",
               "The deposit indicator is team-wide. It does not identify the carrier's deposit or a cancelled channel.",
               "Repeated episodes within a replay are dependent. Rankings nominate known training maps only and have no strength or causal interpretation."],
    "replay_summary_sha256": sha256(source.read_bytes()).hexdigest(),
    "training_manifest_sha256": sha256(map_manifest.read_bytes()).hexdigest(),
    "outcome_horizon_rounds": horizon, "pressure_bands": totals,
    "training_fixture_candidates": fixtures,
    "episodes": episodes,
}
(output_dir / "LADDER_CARRIER_PRESSURE_FIXTURES.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"pressure_bands": totals, "training_fixture_candidates": fixtures[:8]}, indent=2))
