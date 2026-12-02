"""Select two strength-test margins by decision coverage, with no outcome labels."""
import json
from pathlib import Path
import sys

import numpy as np
import torch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "native_pointer_reference"))
from qat_upper import NativeUpper
from export_query import values

torch.set_num_threads(2)
rng = np.random.default_rng(109)
header = (root/"race-control/v108-baseline-preflight/bots/submission/src/nn_weights.h").read_text()
model = NativeUpper(*(values(header,name,True) for name in ("kT_W1_TQ","kT_b1Q","kP_target_qW_TQ",
                    "kP_target_qbQ","kP_target_kWQ","kP_target_kbQ","kP_target_EQ")))
states = []
keys = ("h0","camps","present","valid","vslot")
for cycle in range(5):
    path = root/f"runs/v109-balanced160/cycle{cycle}/data/data.npz"
    with np.load(path,allow_pickle=False) as d:
        ix = np.sort(rng.choice(len(d["action"]),4096,replace=False))
        states.append({k:torch.from_numpy(d[k][ix]) for k in keys})
d = {k:torch.cat([s[k] for s in states]) for k in keys}
with torch.no_grad():
    raw,_ = model(d["h0"],d["camps"],d["present"])
    raw = raw.double().masked_fill(~d["valid"],-torch.inf)
rr = torch.arange(len(raw))
def choose(bonus):
    logits = raw.clone()
    logits[rr,d["vslot"]] += bonus
    max_score,pick = logits.max(dim=1)
    return torch.where(logits[rr,d["vslot"]]==max_score,d["vslot"],pick)
baseline = choose(2.0)
grid = np.arange(0,4.01,.25)
rows = []
for m in grid:
    pick = choose(float(m))
    rows.append({"bonus":float(m),"flip_rate":float((baseline!=pick).double().mean()),
                 "handcrafted_pick_rate":float((pick==d["vslot"]).double().mean())})
def select(less):
    eligible = [r for r in rows if (r["bonus"]<2) == less and r["bonus"]!=2]
    return min(eligible,key=lambda r:(abs(r["flip_rate"]-.05),abs(r["bonus"]-2)))
report = {
    "training_only_states":len(raw),
    "target": "Closest to 5% deterministic-choice disagreement with v109, separately on either side of its 2.0 bonus. No wins or reward labels used.",
    "baseline":next(r for r in rows if r["bonus"]==2),
    "chosen":{"lower":select(True),"higher":select(False)},
    "grid":rows,
}
print(json.dumps(report,indent=2))
