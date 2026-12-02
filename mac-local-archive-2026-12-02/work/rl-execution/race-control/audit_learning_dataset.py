"""Verify the 1,024-game corpus and describe who contributes its training signal."""
from collections import Counter, defaultdict
from hashlib import file_digest
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
runs = root / "runs/live-v108-learning01"
outputs = root.parent.parent / "outputs/rl-execution"
manifest = json.loads((outputs / "EVALUATION_MAP_MANIFEST.json").read_text())["maps"]
train = {m["sha256"]: m["family"] for m in manifest if m["split"] == "training"}
held_out = {m["sha256"] for m in manifest if m["split"] != "training"}
held_out |= {m["sha256"] for m in json.loads((root/"race-control/new-map-panel.json").read_text())["maps"]}
assert not train.keys() & held_out
episode_keys = set()
scenarios = Counter()
families = defaultdict(Counter)
opponents = defaultdict(Counter)
sides = defaultdict(Counter)
total = Counter()
logp_max = 0.0
cycles = []
for index in range(32):
    folder = runs / f"cycle{index}/data"
    data = json.loads((folder / "manifest.json").read_text())
    collection = json.loads((folder / "collection_report.json").read_text())
    plan = json.loads((folder.parent / "raw/plan.json").read_text())
    assert data["engine_sha256"] == "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
    assert data["wasm_sha256"] == plan["candidate_wasm_sha256"]
    assert data["native_header_sha256"] == plan["native_header_sha256"]
    assert data["policy_seed"] == plan["policy_seed"]
    assert collection["native_logits_bit_exact"] and collection["all_command_completion_markers_matched"]
    assert collection["max_logp_error"] < 2e-4
    logp_max = max(logp_max, collection["max_logp_error"])
    assert len(data["episodes"]) == collection["games"] == 32
    with (folder / "data.npz").open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == data["data_sha256"], folder
    episodes = data["episodes"]
    assert sum(e["rows"] for e in episodes) == collection["rows"]
    for ep in episodes:
        assert ep["map_sha256"] in train and ep["map_sha256"] not in held_out
        assert train[ep["map_sha256"]] == ep["family"]
        assert ep["complete_command_producer"] and ep["status"] == "terminated"
        assert ep["key"] not in episode_keys
        assert ep["rows"] > 0 and ep["outcome"] in (-1, 0, 1)
        episode_keys.add(ep["key"])
        scenario = (ep["map_sha256"], ep["side"], plan["opponents"][ep["opponent"]]["sha256"])
        scenarios[scenario] += 1
        outcome = {1: "wins", 0: "draws", -1: "losses"}[ep["outcome"]]
        for bucket in (total, opponents[ep["opponent"]], sides[ep["side"]], families[ep["family"]]):
            bucket.update({"games": 1, "decision_rows": ep["rows"], outcome: 1})
    cycles.append({"cycle": index, "games": len(episodes), "decisions": collection["rows"], "policy_seed": data["policy_seed"],
                   "policy_wasm_sha256": data["wasm_sha256"], "data_sha256": data["data_sha256"]})

report = {
    "status": "PASS_VERIFIED_ARCHIVED_CORPUS",
    "scope": "32 batches of v109-derived exploratory engine-3 training, not live ladder action labels.",
    "checks": ["File hashes match all manifests", "Unique episode identity", "Map hashes on training allowlist and absent from both evaluation manifests",
               "All episodes terminated and command producers complete", "Native logits replay bit-exact at collection",
               "Sampled log probabilities matched replay at collection"],
    "total": total,
    "max_archived_log_probability_replay_error": logp_max,
    "unique_setup_cells_ignoring_training_policy": len(scenarios),
    "setup_repetition_histogram": dict(sorted(Counter(scenarios.values()).items())),
    "explanation_of_repetition": "Same map, side and opponent binary can recur with a different training policy or policy RNG seed. Such episodes are different draws but not independent map/opponent coverage.",
    "opponents": opponents, "map_families": families, "sides": sides, "batches": cycles,
}
print(json.dumps(report,indent=2))
