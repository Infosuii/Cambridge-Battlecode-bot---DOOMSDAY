"""Build the fixed learning endpoint on the user-confirmed v108 source."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parent
parser = argparse.ArgumentParser()
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--baseline-preflight", action="store_true")
mode.add_argument("--diagnostic-cycle", type=int, choices=range(32))
args = parser.parse_args()
identity = json.loads((root / "active-bot/BASE_IDENTITY_CONFIRMED.json").read_text())
protocol = json.loads((here / "final-protocol.json").read_text())
training = root / "runs/live-v108-learning01"
archive = Path(identity["source_zip"])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if digest(archive) != identity["source_zip_sha256"]:
    raise ValueError("The v108 source archive differs from the pinned input")
header = None
games = 0
if not args.baseline_preflight:
    status = json.loads((training / "status.json").read_text())
    if status["stage"] != "training_complete_not_validated":
        raise RuntimeError("The fixed training block has not completed")
    plan = json.loads((training / "plan.json").read_text())
    completed = status["completed"]
    games = len(completed) * plan["games_per_cycle"]
    assert games == protocol["training_games"]
    assert [batch["cycle"] for batch in completed] == list(range(len(completed)))
    batch = completed[-1]
    if args.diagnostic_cycle is not None:
        batch = completed[args.diagnostic_cycle]
        games = (batch["cycle"] + 1) * plan["games_per_cycle"]
        header = training / f"cycle{batch['cycle']}/update/nn_weights.h"
    else:
        header = Path(status["latest_header"])
    assert digest(header) == batch["header_sha256"]

name = "v108-baseline-preflight" if header is None else "v108-trained-endpoint"
if args.diagnostic_cycle is not None:
    name = f"v108-checkpoint-{games}"
project = here / name
submission = project / "bots/submission"
submission.mkdir(parents=True)
with ZipFile(archive) as z:
    files = z.namelist()
    assert len(files) == len(set(files)) == identity["verified_source_files"]
    for name in files:
        parts = Path(name).parts
        assert len(parts) == 2 and parts[0] == "src" and parts[1] not in {".", ".."}
        target = submission / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(z.read(name))
weights = submission / "src/nn_weights.h"
if header is not None:
    shutil.copyfile(header, weights)

runtime = root / "current-runtime-project"
for name in ("sdk", "cmake"):
    (project / name).symlink_to(runtime / name, target_is_directory=True)
shutil.copyfile(runtime / "cambc.toml", project / "cambc.toml")
wasm = project / "release.wasm"
with (project / "build.log").open("w") as log:
    subprocess.run([str(root / "runtime-v5/cambc"), "build", "submission", "--release", "--output", str(wasm)],
                   cwd=project, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
wasm_sha = digest(wasm)
if args.baseline_preflight:
    assert wasm_sha == protocol["frozen_artifacts"]["v108"], "Baseline rebuild differs"
else:
    assert wasm_sha != protocol["frozen_artifacts"]["v108"], "Training produced identical release bytes"
receipt = dict(wasm_sha256=wasm_sha, header_sha256=digest(weights), training_games=games,
               base_source_zip_sha256=identity["source_zip_sha256"],
               protocol_sha256=digest(here / "final-protocol.json"),
               source_changes=[] if header is None else ["src/nn_weights.h"])
(project / "artifact.json").write_text(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(dict(path=str(wasm), **receipt)))
