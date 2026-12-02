"""Compare quantized logits on identical, training-only consumed states."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root / "native_pointer_reference"))
from qat_upper import NativeUpper
from export_query import values

parser = argparse.ArgumentParser()
parser.add_argument("--training-run", type=Path, default=root / "runs/live-v108-learning01")
parser.add_argument("--output", type=Path, default=here / "checkpoint-drift.json")
args = parser.parse_args()
training = args.training_run.resolve()
status = json.loads((training / "status.json").read_text())
assert status["stage"] == "training_complete_not_validated"
completed = [batch["cycle"] for batch in status["completed"]]
assert completed == list(range(len(completed)))
sample_cycles = (0, 3, 7, 15, 23, 31) if len(completed) == 32 else tuple(completed)
checkpoint_cycles = (0, 3, 15, 31) if len(completed) == 32 else tuple(completed)
torch.set_num_threads(2)
rng = np.random.default_rng(108)
keys = ("h0", "camps", "present", "valid", "vslot", "action", "old_logp")
batches = []
for cycle in sample_cycles:
    data = training / f"cycle{cycle}/data"
    metadata = json.loads((data / "manifest.json").read_text())
    assert metadata["temperature"] == .5 and metadata["v92_bonus"] == 2
    with np.load(data / "data.npz", allow_pickle=False) as z:
        chosen = np.sort(rng.choice(len(z["action"]), min(4096, len(z["action"])), replace=False))
        batches.append({key: torch.from_numpy(z[key][chosen]) for key in keys})
states = {key: torch.cat([batch[key] for batch in batches]) for key in keys}


def score(header, data):
    h = header.read_text()
    model = NativeUpper(*(values(h, key, True) for key in (
        "kT_W1_TQ", "kT_b1Q", "kP_target_qW_TQ", "kP_target_qbQ",
        "kP_target_kWQ", "kP_target_kbQ", "kP_target_EQ")))
    with torch.no_grad():
        logits, _ = model(data["h0"], data["camps"], data["present"])
        logits = logits.double()
        rows = torch.arange(len(logits))
        logits[rows, data["vslot"]] += 2
        logits.masked_fill_(~data["valid"], -torch.inf)
        lp = torch.log_softmax(logits / .5, dim=1)
        max_score, picks = logits.max(dim=1)
        picks = torch.where(logits[rows, data["vslot"]] == max_score, data["vslot"], picks)
        return logits, lp, picks


for cycle, batch in zip(sample_cycles, batches):
    _, lp, _ = score(training / f"cycle{cycle}/raw/policy_header.h", batch)
    assert (lp[torch.arange(len(lp)), batch["action"]] - batch["old_logp"]).abs().max() < 2e-4

baseline = here / "v108-baseline-preflight/bots/submission/src/nn_weights.h"
base_logits, base_lp, base_picks = score(baseline, states)
top = base_logits.topk(2, dim=1).values
margin = top[:, 0] - top[:, 1]
multi = states["valid"].sum(1) >= 2
records = []
for cycle in checkpoint_cycles:
    header = training / f"cycle{cycle}/update/nn_weights.h"
    _, lp, picks = score(header, states)
    kl = (base_lp.exp() * (base_lp - lp).masked_fill(~states["valid"], 0)).sum(1)
    changed = picks != base_picks
    records.append(dict(
        training_games=(cycle + 1) * 32,
        average_base_to_checkpoint_kl=float(kl.mean()),
        greedy_flip_rate=float(changed.double().mean()),
        baseline_reference_pick_rate=float((base_picks == states["vslot"]).double().mean()),
        candidate_reference_pick_rate=float((picks == states["vslot"]).double().mean()),
        baseline_margin_median_on_flips=float(margin[changed].median()) if changed.any() else None,
    ))
result = dict(scope="Exact quantized head replay on sampled training states. Cannot attribute downstream game outcomes to any flip.",
              audited_states=len(base_picks), multislot_states=int(multi.sum()), checkpoints=records)
with args.output.open("x") as out:
    json.dump(result, out, indent=2)
    out.write("\n")
print(json.dumps(result))
