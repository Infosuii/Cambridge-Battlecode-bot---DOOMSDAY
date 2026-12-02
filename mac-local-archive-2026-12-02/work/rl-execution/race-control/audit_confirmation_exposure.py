"""Audit existing match results before reserving maps for future evaluation."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

race = Path(__file__).resolve().parent
workspace = race.parent
out = workspace.parents[1] / "outputs/rl-execution"
official = workspace / "current-runtime-project/maps"
panel_path = race / "new-map-panel.json"
panel = json.loads(panel_path.read_text())["maps"]
old = json.loads((out / "EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
exposed = defaultdict(set)


def family(name):
    stem = Path(name).stem
    return re.sub(r"-?v\d+$", "", re.sub(r"^\d+", "", stem))


def observe(name, evidence):
    if isinstance(name, str) and name.endswith(".map26a"):
        exposed[name].add(evidence)


outcome_count = 0
for results in sorted(race.glob("*/games.jsonl")):
    for line in results.read_text().splitlines():
        row = json.loads(line)
        if row.get("score") in (0, .5, 1):
            observe(row.get("map"), str(results.relative_to(workspace)))
            outcome_count += 1
for name in ("MATCH_SET3_REVIEW.json", "LIVE_V92_REPLAY_REVIEW.json",
             "MATCH_SET2_88a_REPLAYS.json", "MATCH_SET2_893_REPLAYS.json"):
    data = json.loads((out / name).read_text())
    for replay in data["matches"]:
        observe(replay.get("map"), name)
        for m in replay.get("map_exact_matches", []):
            observe(m, name)
for plan in sorted((workspace / "runs").glob("**/raw/plan.json")):
    if not plan.with_name("results.json").exists():
        continue
    result = json.loads(plan.with_name("results.json").read_text())
    for run in result["games"]:
        if run.get("returncode") == 0:
            observe(run.get("map"), str(plan.relative_to(workspace)))

official_hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in official.glob("*.map26a")}
for m in panel:
    assert official_hashes[m["file"]] == m["sha256"]

known_families = defaultdict(set)
known_hashes = defaultdict(set)
for name in exposed:
    known_families[family(name)].add(name)
    if name in official_hashes:
        known_hashes[official_hashes[name]].add(name)

audit = []
for m in panel:
    name = m["file"]
    matches = set(exposed.keys()) & (known_families[family(name)] | known_hashes[m["sha256"]])
    audit.append({**m, "evidence": {n: sorted(exposed[n]) for n in sorted(matches)}})
old_names = {m["file"] for m in old}
panel_names = {m["file"] for m in panel}
outside = sorted(official_hashes.keys() - old_names - panel_names)
report = {
    "scope": "Audits locally recorded completed matches, training results and archived replay summaries. Does not infer external Agent2 pretraining or unpublished PC exposure.",
    "official_maps_hash_verified": len(official_hashes),
    "local_evaluation_rows_read": outcome_count,
    "panel_map_count": len(panel),
    "panel_maps_with_local_outcomes": sum(bool(m["evidence"]) for m in audit),
    "panel": audit,
    "new_pool_maps_outside_legacy_and_panel": {
        n: sorted(exposed[n]) for n in outside
    },
    "interpretation": "The 04 panel is an established regression benchmark. A fresh confirmation claim requires a separately frozen panel and evidence of candidate-selection isolation.",
}
(out / "CONFIRMATION_PANEL_EXPOSURE.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: v for k, v in report.items() if k != "panel"}, indent=2))
