"""Join logged camp commands to the official engine's reward-collection events."""
from bisect import bisect_right
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess

from gem_accounting import audit
from upper_rows import read

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--current", action="store_true")
args = parser.parse_args()
if args.current:
    probe = root / "race-control/camp-identity-probe"
    runtime = root / "current-runtime-project"
    cli = root / "runtime-v5/cambc"
    engine_hash = "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
    # Sample fixed points across the training trajectory before inspecting outcomes.
    folders = [root / f"runs/live-v108-learning01/cycle{i}/raw" for i in (0, 8, 16, 31)]
else:
    probe = root / "race-control/camp-identity-probe-v2"
    runtime = root / "mac-project"
    cli = root / ".venv/bin/cambc"
    engine_hash = "85aa7167b44db7cea97509f55e997750520e33d644e9f4f90d6128c50eba1d21"
    folders = [root / "runs/native-upper-u0-mac32-02"] + [
        root / f"runs/native-upper-continuation-01/cycle{i}/raw" for i in range(1, 5)
    ]
manifest = json.loads((root.parent.parent / "outputs/rl-execution/EVALUATION_MAP_MANIFEST.json").read_text())
training_hashes = {m["sha256"] for m in manifest["maps"] if m["split"] == "training"}
plans = {folder: json.loads((folder / "plan.json").read_text()) for folder in folders}
map_info = {}
for plan in plans.values():
    assert plan["schema"] == "jd-native-upper-command-v3"
    for m in plan["maps"]:
        assert m["sha256"] in training_hashes
        assert map_info.setdefault(m["file"], m)["sha256"] == m["sha256"]

def camp_identity(name):
    map_path = runtime / "maps" / name
    assert sha256(map_path.read_bytes()).hexdigest() == map_info[name]["sha256"]
    out = probe / ("identity-" + map_path.stem)
    command = [
        str(cli), "__run-match", "--rounds", "1",
        "--map", str(map_path), "--outdir", str(out), "--json",
        "--fuel-quantum", "100000", "--log-limit", "1048576",
        "--label", "probe-a", "--language", "cpp", str(probe / "probe.wasm"),
        "--", "--label", "probe-b", "--language", "cpp", str(probe / "probe.wasm"),
    ]
    subprocess.run(command, check=True, cwd=runtime, capture_output=True, timeout=30)
    observed = []
    for side in ("a", "b"):
        log = (out / f"team-{side}.stdout").read_bytes().replace(b"\0", b"").decode()
        current = {}
        for line in log.splitlines():
            if not line.startswith("GROUP "):
                continue
            _, idx, handle, *tiles = line.split()
            current[int(idx)] = (int(handle), frozenset(tuple(map(int, xy.split(","))) for xy in tiles))
        assert current and list(current) == list(range(len(current))), name
        assert len({handle for handle, _ in current.values()}) == len(current), name
        observed.append(current)
    assert observed[0] == observed[1], name
    return name, observed[0]

with ThreadPoolExecutor(max_workers=2) as workers:
    groups_by_map = dict(workers.map(camp_identity, sorted(map_info)))

horizons = (10, 20, 40)
counts = defaultdict(Counter)
per_game = []
n_rows = n_games = n_location_matches = n_events = 0
for folder, plan in plans.items():
    runs = json.loads((folder / "results.json").read_text())
    assert len(runs["games"]) == 32
    for match in runs["games"]:
        assert match["returncode"] == 0
        n_games += 1
        name = match["map"]
        info = map_info[name]
        groups = groups_by_map[name]
        tiles_by_handle = {handle: tiles for handle, tiles in groups.values()}
        stats = json.loads((folder / (match["directory"] + ".json")).read_text())
        assert stats["match"]["mapHash"] == info["sha256"]
        assert stats["match"]["engineBuildHash"] == engine_hash
        audit(stats)
        end = stats["match"]["roundsCompleted"]
        team = "team" + match["side"]
        logs = folder / match["directory"] / ("team-" + match["side"].lower() + ".stdout")
        commands, association = read(logs.read_bytes())
        assert association["producer_markers_complete"] and not association["logging_round_overruns"]
        n_rows += len(commands)

        bodies = {int(c["id"]) for c in stats["champions"] if c["team"] == team}
        assert {x["body"] for x in commands} <= bodies
        team_captures = defaultdict(list)
        own_captures = defaultdict(list)
        for event in stats["events"]:
            if event["kind"] != "gemCollection" or event["owner"].get("team") != team:
                continue
            for entry in event["entries"]:
                if entry["context"] != "campGroup" or int(entry["value"]) <= 0:
                    continue
                target = entry["target"]
                assert target["kind"] == "campGroup"
                handle = int(target["id"])
                assert handle in tiles_by_handle
                n_events += 1
                n_location_matches += (entry["x"], entry["y"]) in tiles_by_handle[handle]
                t = int(entry["timestamp"]["round"])
                team_captures[handle].append(t)
                own_captures[(int(event["owner"]["id"]), handle)].append(t)
        for table in (team_captures, own_captures):
            for times in table.values():
                times.sort()

        game_counts = defaultdict(Counter)
        by_body = defaultdict(list)
        for command in commands:
            by_body[command["body"]].append(command)
        for body, sequence in by_body.items():
            sequence.sort(key=lambda x: x["index"])
            starts = [x for i, x in enumerate(sequence) if i == 0 or sequence[i-1]["chosen"] != x["chosen"]]
            for i, command in enumerate(starts):
                t = command["engine_round"]
                if not 300 <= t <= 800:
                    continue
                handle, _ = groups[command["chosen"]]
                next_switch = starts[i+1]["engine_round"] if i+1 < len(starts) else end+1
                label = "departure" if command["chosen"] != command["reference"] else "reference"
                for h in horizons:
                    if t+h > end:
                        continue
                    bucket = game_counts[(label, h)]
                    bucket["episodes"] += 1
                    bucket["switches_within_horizon"] += next_switch <= t+h
                    for key, times in (("team", team_captures[handle]), ("issuer", own_captures[(body, handle)])):
                        index = bisect_right(times, t)
                        observed = times[index] if index < len(times) else end+1
                        bucket[key + "_aligned_capture"] += observed <= t+h
                        bucket[key + "_aligned_before_next_switch"] += observed <= t+h and observed < next_switch
        for (label, h), record in game_counts.items():
            counts[(match["opponent"], label, h)].update(record)
            per_game.append({"family": info["family"], "map": name, "side": match["side"],
                             "opponent": match["opponent"], "episode_type": label, "horizon": h, **record})
    print(f"{n_games} games, {n_rows} commands", flush=True)

assert n_location_matches >= 0.9*n_events, (n_location_matches, n_events)
summary = []
for (opponent, label, h), record in sorted(counts.items()):
    summary.append({"opponent": opponent, "episode_type": label, "horizon": h, **record,
                    "aligned_team_capture_rate": record["team_aligned_capture"] / record["episodes"],
                    "aligned_issuer_capture_rate": record["issuer_aligned_capture"] / record["episodes"]})
report = {
    "scope": "Descriptive analysis of archived exploratory native-policy rollouts on training maps. The deployed v109 policy is deterministic and these counts do not establish its execution rate.",
    "games": n_games, "maps": len(groups_by_map), "command_rows": n_rows,
    "engine_build_sha256": engine_hash,
    "source_batches": [
        {"folder": str(folder.relative_to(root)), "policy_wasm_sha256": plan["candidate_wasm_sha256"],
         "policy_seed": plan["policy_seed"]}
        for folder, plan in plans.items()
    ],
    "group_identity": {"both_side_sdk_agreement": True, "gem_events": n_events, "gem_event_on_matching_group_tile": n_location_matches},
    "episode_definition": "First logged target or a change of logged target for one champion. Classify by whether the opening command differs from its reference. Start during rounds 300–800; exclude episodes without the full horizon. Count positive gemCollection from that physical camp group, strictly after the command round.",
    "limitations": [
        "The log records the issued target, with gaps and potential executor overrides. It cannot establish an uninterrupted executed intent or prove that the command caused the capture.",
        "Team captures include teammates other than the issuer. Same-round ordering is excluded because command rows lack an engine input index.",
        "Reference and departure episodes visit different states. The comparison is descriptive and must not be used as an off-policy treatment effect.",
    ],
    "summary": summary,
    "per_game": per_game,
}
(probe / "target-capture-link.json").write_text(json.dumps(report, indent=2) + "\n")
