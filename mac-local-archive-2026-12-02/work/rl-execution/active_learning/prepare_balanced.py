"""Prepare a frozen balanced development pilot in an isolated v109 project."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import shutil
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
outputs = root.parent.parent / "outputs/rl-execution"
run = root / "runs/v109-balanced160"
project = root / "race-control/v109-balanced160-source"
identity = json.loads((root / "active-bot/BASE_IDENTITY_CONFIRMED.json").read_text())
archive = Path(identity["source_zip"])
digest = lambda path: sha256(path.read_bytes()).hexdigest()
assert digest(archive) == identity["source_zip_sha256"]
verified = root / "race-control/v108-baseline-preflight"
assert digest(verified / "release.wasm") == identity["local_release_wasm_sha256"]
with ZipFile(archive) as zip_file:
    source = verified / "bots/submission"
    files = {str(p.relative_to(source)) for p in (source / "src").iterdir() if p.is_file()}
    assert set(zip_file.namelist()) == files
    assert all((source / name).read_bytes() == zip_file.read(name) for name in files)

opponents = {
    "v92": root / "mac-project/bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm",
    "nnfinal": root / "race-control/nnfinal/nnfinal.wasm",
    "live108": root / "active-bot/active_release.wasm",
    "x3-economy": root / "race-control/x3-economy-reference/x3.wasm",
}
opponent_hashes = {name: digest(path) for name, path in opponents.items()}
assert opponent_hashes["live108"] == identity["local_release_wasm_sha256"]
assert len(set(opponent_hashes.values())) == len(opponents)

manifest = json.loads((outputs / "EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
families = defaultdict(list)
for m in manifest:
    if m["split"] == "training":
        families[m["family"]].append(m)
assert len(families) == 40
held_out = {m["sha256"] for m in manifest if m["split"] != "training"}
held_out |= {m["sha256"] for m in json.loads((root / "race-control/new-map-panel.json").read_text())["maps"]}
order = sorted(families, key=lambda family: sha256(f"balanced160-map:{family}".encode()).hexdigest())
names = list(opponents)
pairs = ((0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2), (0, 1), (2, 3))
schedule = []
coverage = Counter()
for cycle in range(5):
    maps = []
    for index, family in enumerate(order[8*cycle:8*(cycle+1)]):
        m = min(families[family], key=lambda m: sha256(f"balanced160-layout:{m['sha256']}".encode()).hexdigest())
        assert m["sha256"] not in held_out
        assert digest(root / "mac-project/maps" / m["file"]) == m["sha256"]
        chosen = [names[(offset+cycle) % len(names)] for offset in pairs[index]]
        maps.append({**m, "opponents": chosen})
        coverage.update({name: 2 for name in chosen})
    schedule.append({"cycle": cycle, "seed": 150901+cycle, "maps": maps})
assert coverage == {name: 40 for name in opponents}

project.mkdir()
run.mkdir()
shutil.copytree(verified / "bots/submission/src", project / "bots/submission/src")
shutil.copyfile(verified / "release.wasm", project / "active_release.wasm")
shutil.copyfile(root / "active-bot/BASE_IDENTITY_CONFIRMED.json", project / "BASE_IDENTITY_CONFIRMED.json")
runtime = root / "current-runtime-project"
shutil.copyfile(runtime / "cambc.toml", project / "cambc.toml")
for directory in ("sdk", "cmake"):
    (project / directory).symlink_to(runtime / directory, target_is_directory=True)

header = project / "bots/submission/src/nn_weights.h"
plan = {
    "objective": "Compare a fixed balanced opponent schedule with the prior exploratory training setup",
    "engine_hash": "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "starting_header": str(header),
    "starting_header_sha256": digest(header),
    "starting_wasm_sha256": identity["local_release_wasm_sha256"],
    "training_games": sum(coverage.values()),
    "opponents": opponent_hashes,
    "games_per_opponent": coverage,
    "checkpoint_policy": "Fixed endpoint after five batches. No checkpoint selection on evaluation maps.",
    "scope": "40 training families, one layout per family, two opponent binaries per map and both sides. This changes opponent mix, sampled maps and policy seeds relative to previous runs; it does not isolate opponent balance alone.",
}
(run / "schedule.json").write_text(json.dumps(schedule, indent=2) + "\n")
(run / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
print(json.dumps(plan, indent=2))
