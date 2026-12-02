"""Supplement the frozen pilot with competitive, previously unplayed builds."""
import json
from pathlib import Path
import subprocess
import sys

workspace = Path(__file__).resolve().parents[2]
race = workspace / "race-control"
out = workspace.parents[1] / "outputs/rl-execution"
runs = {"v86h": "sparring-matched-carrier-strong-dev",
        "cpg": "sparring-matched-carrier-cpg-dev"}
original = json.loads((out / "SPARRING_MATCHED_CARRIER_MAC_PILOT.json").read_text())
trained_hashes = {h for arm in original["training"].values() for h in arm["opponent_artifact_sha256"].values()}
rows = []
pairs = []
artifacts = {arm: original["evaluation_artifacts"][arm] for arm in ("candidate", "parent-trained")}
common_plan = None
for opponent, name in runs.items():
    folder = race / name
    plan = json.loads((folder / "plan.json").read_text())
    assert all(plan["artifacts"][arm] == digest for arm, digest in artifacts.items() if arm not in runs)
    assert plan["artifacts"][opponent] not in trained_hashes
    if common_plan is None:
        common_plan = plan
    else:
        assert all(plan[k] == common_plan[k] for k in ("maps", "fuel", "rounds", "engine_sha256", "baseline_arm"))
    artifacts[opponent] = plan["artifacts"][opponent]
    pairs.extend(p for p in plan["pairs"] if p[1] == opponent)
    rows.extend(row for line in (folder / "games.jsonl").read_text().splitlines()
                if (row := json.loads(line))["opponent"] == opponent)
alias = "jd-g5070-1104"
assert common_plan["artifacts"][alias] == original["training"]["control"]["opponent_artifact_sha256"]["v92"]
combined = race / "sparring-matched-carrier-independent-dev"
combined.mkdir(exist_ok=True)
(combined / "plan.json").write_text(json.dumps({**common_plan, "pairs": pairs, "artifacts": artifacts}, indent=2) + "\n")
(combined / "games.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
evaluation = json.loads(subprocess.check_output(
    [sys.executable, str(race / "summarize.py"), combined.name], text=True))
assert evaluation["games"] == 120 and set(evaluation["paired_by_opponent"]) == runs.keys()
alias_report = json.loads(subprocess.check_output(
    [sys.executable, str(race / "summarize.py"), runs["v86h"]], text=True))
report = {
    "scope": "Supplemental evaluation of the same two frozen Mac endpoints on reused development map families.",
    "v86h_source_ref": "95ae6d26dd4b909dffcacee68af96e5063e60134",
    "opponent_sources": {"v86h": "bots/v86h/src", "cpg": "Local pinned CPG reference"},
    "limitations": ["v86h and CPG have distinct release hashes absent from the pilot's training batch.",
                    "JD-G5070 rebuilt byte-identically to the v92 training opponent and is reported separately.",
                    "Both evaluations share the same single training seed and historical learner base."],
    "evaluation_artifacts": artifacts, "evaluation": evaluation,
    "excluded_alias": {"sha256": common_plan["artifacts"][alias],
                       "matchups": [m for m in alias_report["matchups"] if m["opponent"] == alias]},
}
(out / "SPARRING_MATCHED_CARRIER_STRONG_OPPONENTS.json").write_text(json.dumps(report, indent=2) + "\n")
for row in evaluation["matchups"]:
    print(row["arm"], row["opponent"], row["wins"], row["draws"], row["games"])
print(evaluation["bayesian_bootstrap_of_candidate_minus_baseline"])
