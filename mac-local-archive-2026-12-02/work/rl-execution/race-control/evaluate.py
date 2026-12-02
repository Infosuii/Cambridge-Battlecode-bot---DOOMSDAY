"""Paired local evaluation, retaining compact per-game outcomes and failures."""
from concurrent.futures import ThreadPoolExecutor
import argparse
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
from carrier_events import measure as measure_carriers

here = Path(__file__).resolve().parent
root = here.parent
runtime = root / "current-runtime-project"
engine_sha256 = "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
parser = argparse.ArgumentParser()
parser.add_argument("run")
parser.add_argument("candidate", type=Path)
parser.add_argument("mode", choices=["candidate-only"], nargs="?")
panels = parser.add_mutually_exclusive_group()
panels.add_argument("--reserved", action="store_true")
panels.add_argument("--final-panel", action="store_true")
panels.add_argument("--repeat-panel", type=Path)
parser.add_argument("--check-plan", action="store_true")
parser.add_argument("--baseline", metavar="NAME=WASM")
parser.add_argument("--opponent", action="append", default=[], metavar="NAME=WASM")
parser.add_argument("--territory-metrics", action="store_true")
parser.add_argument("--economy-metrics", action="store_true")
parser.add_argument("--carrier-metrics", action="store_true")
args = parser.parse_args()
if args.final_panel and (args.opponent or args.baseline):
    parser.error("--opponent and --baseline cannot override a frozen final panel")

def named_bot(spec, reserved):
    name, separator, path = spec.partition("=")
    if not separator or not path or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        parser.error(f"invalid bot specification: {spec}")
    if name in reserved:
        parser.error(f"duplicate or reserved bot name: {name}")
    return name, Path(path).resolve()

output = here / args.run
candidate = args.candidate.resolve()
maps = json.loads((root.parent.parent / "outputs/rl-execution/EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
if args.final_panel:
    manifest = here / "new-map-panel.json"
    protocol = json.loads((here / "final-protocol.json").read_text())
    assert hashlib.sha256(manifest.read_bytes()).hexdigest() == protocol["map_panel_sha256"]
    maps = json.loads(manifest.read_text())["maps"]
elif args.repeat_panel is not None:
    previous = json.loads((args.repeat_panel / "plan.json").read_text())
    maps = previous["maps"]
elif args.reserved:
    reserved = root.parent.parent / "outputs/rl-execution/CONFIRMATION_ELIGIBLE_MANIFEST.json"
    maps = json.loads(reserved.read_text())["maps"]
else:
    maps = [m for m in maps if m["split"] == "development"]
baseline, baseline_wasm = "v108", root / "active-bot/active_release_restored.wasm"
if args.baseline:
    baseline, baseline_wasm = named_bot(args.baseline, {"candidate", "nnfinal", "v92"})
bots = {
    baseline: baseline_wasm,
    "candidate": candidate,
    "nnfinal": here / "nnfinal/nnfinal.wasm",
    "v92": root / "mac-project/bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm",
}
opponents = ("nnfinal", "v92")
if args.final_panel:
    assert args.mode is None
    for name in ("decrest", "wardens"):
        bots[name] = root / f"mac-project/bots/jd-public-{name}-frozen/.cambc/build-release/bot-injected.wasm"
    opponents = tuple(protocol["opponents"])
pairs = [(arm, opponent) for arm in (baseline, "candidate") for opponent in opponents]
pairs.append(("candidate", baseline))
if args.opponent:
    custom = {}
    for spec in args.opponent:
        name, path = named_bot(spec, {baseline, "candidate", *custom})
        custom[name] = path
    bots = {**{arm: bots[arm] for arm in (baseline, "candidate")}, **custom}
    arms = ("candidate",) if args.mode == "candidate-only" else (baseline, "candidate")
    pairs = [(arm, opponent) for arm in arms for opponent in custom]
elif args.mode == "candidate-only":
    pairs = [("candidate", opponent) for opponent in (*opponents, baseline)]

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

for m in maps:
    assert hash_file(runtime / "maps" / m["file"]) == m["sha256"], m

def spawn_centers(map_info):
    log = (here / "current-pool-geometry" / Path(map_info["file"]).stem / "team-a.stdout").read_text()
    header = next(line for line in log.splitlines() if line.startswith("JDMAP "))
    _, width, height, _ = header.split()
    width, height = int(width), int(height)
    tile_row = next(line for line in log.splitlines() if line.startswith("JDTILES "))
    tiles = bytes.fromhex(tile_row.split()[1])
    assert len(tiles) == width * height, map_info["file"]
    centers = {}
    for side, flag in (("A", 16), ("B", 32)):
        positions = [(i % width, i // width) for i, tile in enumerate(tiles) if tile & flag]
        assert positions
        centers[side] = tuple(sum(axis) / len(positions) for axis in zip(*positions))
    return centers

centers_by_map = {m["file"]: spawn_centers(m) for m in maps} if args.territory_metrics else {}
artifacts = {k: hash_file(v) for k, v in bots.items()}
if args.final_panel:
    assert all(artifacts[k] == v for k, v in protocol["frozen_artifacts"].items())
if args.repeat_panel is not None:
    assert args.mode == "candidate-only"
    assert baseline == previous.get("baseline_arm", "v108")
    assert all(artifacts[k] == previous["artifacts"][k] for k in (baseline, *(opponent for _, opponent in pairs)))
    if args.opponent:
        assert all([baseline, opponent] in previous["pairs"] for _, opponent in pairs)
    assert previous["fuel"] == 100000 and previous["rounds"] == 2000
plan = {
    "maps": maps, "pairs": pairs, "fuel": 100000, "rounds": 2000,
    "engine_sha256": engine_sha256,
    "provisional_reserved": args.reserved,
    "panel": "final" if args.final_panel else "reused" if args.repeat_panel else "provisional reserved" if args.reserved else "development",
    "baseline_reference": str((args.repeat_panel / "games.jsonl").resolve()) if args.repeat_panel else None,
    "baseline_arm": baseline,
    "artifacts": artifacts,
    "custom_opponents": bool(args.opponent),
    "territory_metrics": args.territory_metrics,
    "economy_metrics": args.economy_metrics,
    "carrier_metrics": args.carrier_metrics,
}
if args.check_plan:
    print(json.dumps(dict(maps=len(maps), games=len(maps) * 2 * len(pairs), artifacts=artifacts)))
    raise SystemExit(0)
if args.final_panel:
    expected = json.loads((candidate.parent / "artifact.json").read_text())
    assert expected["wasm_sha256"] == artifacts["candidate"] and expected["training_games"] == protocol["training_games"]
    assert expected["protocol_sha256"] == hash_file(here / "final-protocol.json")
output.mkdir()
(output / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")

def economy_checkpoints(stats):
    checkpoints = (100, 300, 500, 800)
    metrics = {"gems", "earnedGold", "spentGold", "monsterDamageDone", "deaths"}
    phases = {
        str(round_no): {team: {"camp_gems": 0, "kill_gems": 0, "banked_gems": 0, "lost_gems": 0}
                        for team in ("teamA", "teamB")}
        for round_no in checkpoints if stats["match"]["roundsCompleted"] > round_no
    }
    for event in stats["events"]:
        team = event["owner"].get("team")
        if team not in ("teamA", "teamB"):
            continue
        for entry in event["entries"]:
            key = {"gemSubmission": "banked_gems", "gemLoss": "lost_gems"}.get(event["kind"])
            if event["kind"] == "gemCollection":
                key = {"campGroup": "camp_gems", "champion": "kill_gems"}.get(entry["context"])
            if key:
                for round_no, snapshot in phases.items():
                    if entry["timestamp"]["round"] <= int(round_no):
                        snapshot[team][key] += int(entry["value"])
    for series in stats["championTimelines"]:
        metric = series["metric"]
        team = series["owner"]["team"]
        if metric not in metrics:
            continue
        start = 0
        for run in series["runs"]:
            end = start + run["duration"]
            for round_no, snapshot in phases.items():
                if start <= int(round_no) < end:
                    totals = snapshot[team]
                    totals[metric] = totals.get(metric, 0) + float(run["value"])
            start = end
    return phases

def run(cell):
    arm, opponent, map_info, side = cell
    key = "-".join((arm, opponent, Path(map_info["file"]).stem, side))
    folder = output / key
    stats = output / (key + ".json")
    teams = [arm, opponent] if side == "A" else [opponent, arm]
    bot_args = [["--label", team, "--language", "cpp", str(bots[team])] for team in teams]
    cmd = [str(root / "runtime-v5/cambc"), "__run-match", "--rounds", "2000",
           "--map", str(runtime / "maps" / map_info["file"]), "--outdir", str(folder),
           "--statistics", str(stats), "--json", "--fuel-quantum", "100000",
           "--log-limit", "0", *bot_args[0], "--", *bot_args[1]]
    p = subprocess.run(cmd, cwd=runtime, capture_output=True, text=True, timeout=180)
    if p.returncode:
        raise RuntimeError(f"{key}: {p.stderr[-1500:]}")
    d = json.loads(stats.read_text())
    match = d["match"]
    assert match["engineBuildHash"] == engine_sha256
    assert match["mapHash"] == map_info["sha256"], key
    team = "team" + side
    outcome = match["outcome"]
    assert outcome in {"teamA", "teamB", "draw"}, (key, outcome)
    assert d["diagnostics"]["detailedCaptureComplete"], key
    row = dict(arm=arm, opponent=opponent, map=map_info["file"], family=map_info["family"],
               map_sha256=match["mapHash"], engine_sha256=match["engineBuildHash"],
               side=side, seed=match["seed"], score=.5 if outcome=="draw" else int(outcome==team),
               fuel=sum(len(e["entries"]) for e in d["events"] if e["kind"]=="fuelExhausted" and e["owner"].get("team")==team),
               rounds=match["roundsStarted"], faults=d["diagnostics"]["botFaults"])
    for limit in (100, 400):
        row[f"gems_by_{limit}"] = sum(
            int(entry["value"]) for event in d["events"]
            if event["kind"] == "gemSubmission" and event["owner"].get("team") == team
            for entry in event["entries"] if entry["timestamp"]["round"] <= limit
        )
    row["deaths"] = sum(len(event["entries"]) for event in d["events"]
                        if event["kind"] == "death" and event["owner"].get("team") == team)
    if args.economy_metrics:
        row["economy"] = economy_checkpoints(d)
        row["first_death_rounds"] = {
            owner: min((entry["timestamp"]["round"] for event in d["events"]
                        if event["kind"] == "death" and event["owner"].get("team") == "team" + owner
                        for entry in event["entries"]), default=None)
            for owner in ("A", "B")
        }
    if args.carrier_metrics and not any(row["faults"].values()):
        row["carrier_events"] = measure_carriers(d)
    if args.territory_metrics:
        centers = centers_by_map[map_info["file"]]
        for owner in ("A", "B"):
            other = "B" if owner == "A" else "A"
            midgame = [
                event for e in d["events"]
                if e["kind"] == "campClear" and e["owner"].get("team") == "team" + owner
                for event in e["entries"] if 300 <= event["timestamp"]["round"] <= 800
            ]
            deep = 0
            for e in midgame:
                own_dist = max(abs(e["x"] - centers[owner][0]), abs(e["y"] - centers[owner][1]))
                away_dist = max(abs(e["x"] - centers[other][0]), abs(e["y"] - centers[other][1]))
                deep += own_dist > 1.5 * away_dist
            prefix = "own" if owner == side else "opponent"
            row[prefix + "_camp_clears_300_800"] = len(midgame)
            row[prefix + "_deep_camp_clears_300_800"] = deep
    if not any(row["faults"].values()):
        shutil.rmtree(folder)
        stats.unlink()
    return row

cells = [(arm, opp, m, side) for arm, opp in pairs for m in maps for side in ("A", "B")]
with (output / "games.jsonl").open("w") as stream, ThreadPoolExecutor(max_workers=2) as pool:
    for count, row in enumerate(pool.map(run, cells), 1):
        stream.write(json.dumps(row) + "\n")
        stream.flush()
        if count % 10 == 0:
            print(f"{count}/{len(cells)}", flush=True)
