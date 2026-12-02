"""Report a single matched, historical-checkpoint sparring rehearsal."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

workspace = Path(__file__).resolve().parents[2]
trial = Path(__file__).resolve().parent
run = "sparring-matched-carrier-mac-dev"
evaluation = json.loads(subprocess.check_output(
    [sys.executable, str(workspace / "race-control/summarize.py"), run], text=True))
plan = json.loads((workspace / "race-control" / run / "plan.json").read_text())
matched_bytes = (trial / "matched.json").read_bytes()
matched = json.loads(matched_bytes)
training = {}
for arm in ("control", "treatment"):
    folder = trial / arm
    train = json.loads((folder / "update/update_report.json").read_text())
    raw_plan = json.loads((folder / "raw/plan.json").read_text())
    audit = json.loads((folder / "data/collection_report.json").read_text())
    assert train["games"] == audit["games"] == 32 and train["accepted_updates"] == 2
    training[arm] = {
        "starting_header_sha256": raw_plan["native_header_sha256"],
        "collector_sha256": raw_plan["candidate_wasm_sha256"],
        "policy_seed": raw_plan["policy_seed"],
        "games_by_role": matched[arm]["games_by_role"],
        "opponent_artifact_sha256": {name: item["sha256"] for name, item in raw_plan["opponents"].items()},
        "decisions": train["decisions"],
        "accepted_updates": train["accepted_updates"],
        "final_kl": train["final"]["full_old_to_new_conditional_kl"],
        "export_header_sha256": train["export"]["export_sha256"],
    }
assert all(training["control"][k] == training["treatment"][k] for k in
           ("starting_header_sha256", "collector_sha256", "policy_seed"))
assert evaluation["games"] == 180
assert not ({m["sha256"] for m in plan["maps"]} & {m["sha256"] for m in matched["control"]["maps"]})
report = {
    "scope": "Single-seed Mac rehearsal from the historical v109-line actor. Four carrier exposures out of 32 treatment games, with 28 byte-identical learner trajectories shared across arms.",
    "limits": ["The carrier opponent is a local rebuild from R1's published patch, with its own WASM hash.",
               "The development panel is separate from these training maps and has prior project exposure.",
               "Wardens and Khiri are absent from these training batches. The nnfinal snapshot appears in training.",
               "Map-family intervals condition on the two frozen endpoints and do not capture training-seed variability."],
    "matched_schedule_sha256": sha256(matched_bytes).hexdigest(),
    "training": training,
    "evaluation": evaluation,
    "evaluation_artifacts": plan["artifacts"],
}
out = workspace.parents[1] / "outputs/rl-execution/SPARRING_MATCHED_CARRIER_MAC_PILOT.json"
out.write_text(json.dumps(report, indent=2) + "\n")
for row in evaluation["matchups"]:
    print(row["arm"], row["opponent"], row["wins"], row["draws"], row["games"])
print(evaluation["bayesian_bootstrap_of_candidate_minus_baseline"])
