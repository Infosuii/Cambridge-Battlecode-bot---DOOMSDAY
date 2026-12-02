"""Use identical-code paired replays to measure a one-time policy substitution."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess

root = Path(__file__).resolve().parent
workspace = root.parent
parser = argparse.ArgumentParser()
parser.add_argument("--bank", action="store_true")
parser.add_argument("--probe", choices=("one-bank-trip", "one-bank-multislot", "one-bank-scheduled"))
parser.add_argument("--slot", type=int, choices=(1, 2))
args = parser.parse_args()
assert args.probe is None or args.bank
scheduled = args.probe == "one-bank-scheduled"
assert (args.probe in ("one-bank-multislot", "one-bank-scheduled")) == (args.slot is not None)
probe = root / (args.probe or ("one-bank-choice" if args.bank else "one-camp-choice"))
if args.slot is not None:
    probe = probe / f"slot-{args.slot}"
runtime = workspace / "current-runtime-project"
manifest = json.loads((workspace.parent.parent / "outputs/rl-execution/EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
frozen = {}
for m in sorted(manifest, key=lambda m: sha256(("one-camp-pilot:" + m["sha256"]).encode()).hexdigest()):
    if m["split"] == "training":
        frozen.setdefault(m["family"], m)
map_count = 8 if args.bank else 6
offset = 8 if args.slot is not None else 0
maps = list(frozen.values())[offset:offset + map_count]
assert len(maps) == map_count
opponents = {
    "nnfinal": root / "nnfinal/nnfinal.wasm",
    "v92": workspace / "mac-project/bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm",
    "x3-economy": root / "x3-economy-reference/x3.wasm",
}
arms = {
    "control": probe / "control.wasm", "alternate": probe / "alternate.wasm",
    "v109": workspace / "active-bot/active_release_restored.wasm",
}
engine = "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
binary = {name: p.read_bytes() for name,p in (arms | opponents).items()}
assert len(binary["control"]) == len(binary["alternate"])
assert sum(a != b for a,b in zip(binary["control"],binary["alternate"])) == 1
schedule = {}
if scheduled:
    source = root / "one-bank-multislot" / f"slot-{args.slot}" / "pairs.jsonl"
    for line in source.read_text().splitlines():
        row = json.loads(line)
        if row["trigger"] is not None:
            schedule[row["map"], row["opponent"], row["side"]] = row["trigger"]
    assert schedule
    schedule_key = struct.pack("<IIIII", 0x6a7b10d3, 0, args.slot, 0, 0x39f2c85d)
    assert binary["control"].count(schedule_key) == 1
    schedule_offset = binary["control"].index(schedule_key) + 12
plan = {
    "maps": maps, "engine_build_sha256": engine, "fuel_quantum": 100000, "round_cap": 2000,
    "artifacts": {name: sha256(data).hexdigest() for name,data in binary.items()},
    "champion_slot": args.slot if args.slot is not None else 0,
    "intervention": (
        f"For slot {args.slot or 0}, first calm farm turn from rounds 250–899 with 15–80 gems and an altar 1–6 field steps away. Attempt a normal bank trip for at most 13 rounds, subject to normal preemption and stop conditions."
        if args.probe else "For slot 0, first calm farm turn from rounds 250–899 in range of an unlocked altar with 15–80 gems. Try to start a single submission instead of farming."
        if args.bank else "For slot 0, the first eligible calm midgame target decision at round 300–599. Substitute the best eligible alternative when it lies within one logit of the selected camp. Exactly one issued command changes."
    ),
    "placebo": "Exact v109 also plays the first six predetermined map/opponent/side cells to measure perturbation from the probe.",
    "scope": "Training-map mechanism pilot, not a release or generalization test. Changes the command, which the executor can still override.",
}
if scheduled:
    plan["intervention"] = "Check eligibility once, at the slot and round discovered by the earlier instrumented probe."
    plan["placebo"] = "Exact v109 plays every scheduled cell to measure probe perturbation."
    plan["schedule_source_sha256"] = sha256(source.read_bytes()).hexdigest()
    plan["scheduled_cells"] = len(schedule)
(probe / "plan.json").write_text(json.dumps(plan,indent=2)+"\n")
artifacts = probe / "matches"
artifacts.mkdir()

def events_before(stats, until):
    prefix = []
    for event in stats["events"]:
        entries = [entry for entry in event["entries"] if entry["timestamp"]["round"] < until]
        if entries:
            prefix.append((event["kind"], event["owner"], entries))
    return sorted(json.dumps(group, sort_keys=True) for group in prefix)

def run(arm, opponent, map_info, side):
    stem = f"{Path(map_info['file']).stem}-{opponent}-{side}-{arm}"
    out = artifacts / stem
    stats = artifacts / f"{stem}.json"
    path = runtime / "maps" / map_info["file"]
    assert sha256(path.read_bytes()).hexdigest() == map_info["sha256"]
    binary_path = arms[arm]
    if scheduled and arm != "v109":
        marker = schedule[map_info["file"], opponent, side]
        data = bytearray(binary[arm])
        struct.pack_into("<I", data, schedule_offset, int(marker[1]))
        binary_path = out.with_suffix(".wasm")
        binary_path.write_bytes(data)
    first = ["--label", "experiment", "--language", "cpp", str(binary_path)]
    second = ["--label", "opponent", "--language", "cpp", str(opponents[opponent])]
    if side == "B":
        first, second = second, first
    cmd = [
        str(workspace / "runtime-v5/cambc"), "__run-match", "--rounds", "2000",
        "--map", str(path), "--outdir", str(out), "--statistics", str(stats),
        "--json", "--fuel-quantum", "100000", "--log-limit", "1048576", *first, "--", *second,
    ]
    subprocess.run(cmd, cwd=runtime, capture_output=True, check=True, timeout=180)
    d = json.loads(stats.read_text())
    assert d["match"]["mapHash"] == map_info["sha256"] and d["match"]["engineBuildHash"] == engine
    assert d["diagnostics"]["detailedCaptureComplete"]
    assert not any(d["diagnostics"]["botFaults"].values()), stem
    log = (out / f"team-{side.lower()}.stdout").read_bytes().replace(b"\0", b"").decode()
    prefix = "JDBK " if args.bank else "JDCF "
    marks = [line.split() for line in log.splitlines() if line.startswith(prefix)]
    assert len(marks) <= 1
    started = [int(line.split()[1]) for line in log.splitlines() if line.startswith("JDBE ")]
    if args.bank:
        assert len(started) == len(marks) and all(s in (0,1) for s in started), stem
    shutil.rmtree(out)
    stats.unlink()
    if binary_path != arms[arm]:
        binary_path.unlink()
    return d, marks[0] if marks else None, started[0] if started else None

def first_capture(stats, team, camp, start, horizon, champion=None):
    eligible = [
        x["timestamp"]["round"]
        for e in stats["events"] if e["kind"] == "gemCollection" and e["owner"]["team"] == team
        and (champion is None or e["owner"]["id"] == champion)
        for x in e["entries"]
        if x["context"] == "campGroup" and x["target"]["id"] == camp and int(x["value"]) > 0
        and start <= x["timestamp"]["round"] <= start+horizon
    ]
    return min(eligible) if eligible else None

def measure(d, arm, team, t, target, champ):
    outcome = d["match"]["outcome"]
    if args.bank:
        def gems(kind, issuer_only):
            return sum(int(x["value"]) for e in d["events"]
                       if e["kind"]==kind and e["owner"]["team"]==team and (not issuer_only or e["owner"]["id"]==champ)
                       for x in e["entries"] if t is not None and t<=x["timestamp"]["round"]<=t+40)
        return {"win_score":.5 if outcome=="draw" else int(outcome==team),
                "issuer_banked_next40":gems("gemSubmission",True), "team_banked_next40":gems("gemSubmission",False),
                "issuer_lost_next40":gems("gemLoss",True), "team_collected_next40":gems("gemCollection",False)}
    return {
        "win_score": .5 if outcome == "draw" else int(outcome == team),
        "rounds": d["match"]["roundsCompleted"],
        "target_team_capture_round": first_capture(d,team,target,t,40) if t is not None else None,
        "target_issuer_capture_round": first_capture(d,team,target,t,40,champ) if t is not None else None,
        "camp_gems_next40": sum(int(x["value"]) for e in d["events"]
            if e["kind"]=="gemCollection" and e["owner"]["team"]==team
            for x in e["entries"] if x["context"]=="campGroup" and t is not None and t<=x["timestamp"]["round"]<=t+40),
    }

def pair(cell):
    index, m, o, side = cell
    a, am, started_a = run("control",o,m,side)
    b, bm, started_b = run("alternate",o,m,side)
    assert am == bm, (m["file"],o,side,am,bm)
    assert a["match"]["seed"] == b["match"]["seed"] and a["roster"] == b["roster"]
    t, champ, first, second = map(int,am[1:5]) if am else (None, None, None, None)
    cutoff = t if t is not None else 2001
    assert events_before(a,cutoff) == events_before(b,cutoff), (m["file"],o,side,t)
    assert t is not None or a["match"]["outcome"] == b["match"]["outcome"]
    team = "team"+side
    row = {
        "map": m["file"], "family": m["family"], "opponent": o, "side": side, "seed": a["match"]["seed"],
        "trigger": am, "control": measure(a,"control",team,t,first,champ),
        "alternate": measure(b,"alternate",team,t,second,champ),
    }
    if args.bank:
        assert started_a in (0,None)
        row["alternate_bank_started"] = started_b
    if scheduled:
        expected = schedule[m["file"], o, side]
        row["scheduled_trigger"] = expected
        row["matches_original_trigger"] = am == expected
    if scheduled or index < 6:
        pure, marker, _ = run("v109",o,m,side)
        assert marker is None and pure["match"]["seed"] == a["match"]["seed"] and pure["roster"] == a["roster"]
        placebo_cutoff = int(expected[1]) if scheduled else cutoff
        row["placebo_v109"] = {"outcome": pure["match"]["outcome"],
                              "probe_outcome": a["match"]["outcome"],
                              "pretrigger_events_match": events_before(pure,placebo_cutoff)==events_before(a,placebo_cutoff)}
    return row

cells = [(m,o,side) for m in maps for o in opponents for side in ("A","B")]
if scheduled:
    cells = [cell for cell in cells if (cell[0]["file"], cell[1], cell[2]) in schedule]
    assert len(cells) == len(schedule)
with (probe/"pairs.jsonl").open("x") as out, ThreadPoolExecutor(max_workers=2) as workers:
    for i,row in enumerate(workers.map(pair, [(i,*cell) for i,cell in enumerate(cells)]),1):
        out.write(json.dumps(row)+"\n")
        out.flush()
        if i % 6 == 0:
            print(f"{i}/{len(cells)} paired cells",flush=True)
