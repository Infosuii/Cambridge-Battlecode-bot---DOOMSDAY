"""Check the two controlled 32-game PPO updates against the unmodified v109."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean
import sys

import numpy as np
import torch

root = Path(__file__).resolve().parent
workspace = root.parent
sys.path.insert(0, str(workspace/"native_pointer_reference"))
from qat_upper import NativeUpper
from export_query import values

baseline = root/"v108-baseline-preflight/bots/submission/src"
cohorts = {"score and resource baseline": "state", "zero baseline": "zero"}
headers = {"v109": baseline/"nn_weights.h"}
training = workspace/"runs/v109-balanced160"
metadata = json.loads((training/"cycle0/data/manifest.json").read_text())
reports = {
    "state": root/"state-prior-smoke/update/update_report.json",
    "zero": training/"cycle0/update/update_report.json",
}

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def read(run,arm):
    folder = root/run
    plan = json.loads((folder/"plan.json").read_text())
    rows = [json.loads(line) for line in (folder/"games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["pairs"])*len(plan["maps"])*2
    selected = [r for r in rows if r["arm"] == arm]
    indexed = {(r["opponent"],r["map"],r["side"]):r for r in selected}
    assert len(indexed) == len(selected)
    return plan,indexed

old_plan, reference = read("strategy-attribution","v108")
x3_plan,x3 = read("x3-economy-calibration","v108")
valid_opponents = {"nnfinal","v92","x3-economy"}
control = {k:v for k,v in (reference|x3).items() if k[0] in valid_opponents}
data = {"v109":control}
artifacts = {}
train_receipts = {}
assert digest(headers["v109"]) == metadata["native_header_sha256"]
for name, tag in cohorts.items():
    src = root/f"prior32-{tag}/bots/submission/src"
    assert {p.name for p in baseline.iterdir()} == {p.name for p in src.iterdir()}
    assert {p.name for p in baseline.iterdir() if digest(p)!=digest(src/p.name)} == {"nn_weights.h"}
    headers[name] = src/"nn_weights.h"
    receipt = json.loads(reports[tag].read_text())
    assert receipt["games"] == 32 and receipt["decisions"] == sum(ep["rows"] for ep in metadata["episodes"])
    assert receipt["accepted_updates"] == 2 and receipt["export"]["export_sha256"] == digest(headers[name])
    train_receipts[name] = {k:receipt[k] for k in ("baseline","accepted_updates","decisions","reward","final")}
    plan,data[name] = read(f"prior32-{tag}-dev","candidate")
    artifacts[name] = plan["artifacts"]
    assert artifacts[name]["candidate"] == digest(src.parents[2]/"candidate.wasm")
    assert artifacts[name]["live-v109"] == artifacts[name]["v108"] == old_plan["artifacts"]["v108"]
    for p in (old_plan,x3_plan):
        assert all(plan[k]==p[k] for k in ("maps","fuel","rounds","economy_metrics"))
    for op in valid_opponents:
        assert artifacts[name][op] == (x3_plan if op=="x3-economy" else old_plan)["artifacts"][op]
    assert control.keys()=={k for k in data[name] if k[0]!="live-v109"}
    assert all(control[k]["seed"] == data[name][k]["seed"] for k in control)

names = list(cohorts)
assert data[names[0]].keys() == data[names[1]].keys()
assert all(data[names[0]][k]["seed"] == data[names[1]][k]["seed"] for k in data[names[0]])
outcomes = defaultdict(lambda:defaultdict(Counter))
family_delta = {name:defaultdict(list) for name in ("v109",names[1])}
for k in data[names[0]]:
    for name, rows in data.items():
        if k in rows:
            row=rows[k]
            outcomes[k[0]][name].update(games=1,wins=row["score"]==1,draws=row["score"]==.5,
                                        faults=sum(row["faults"].values()))
    if k in control:
        row=data[names[0]][k]
        for name,groups in family_delta.items():
            groups[row["family"]].append(row["score"]-data[name][k]["score"])

def bootstrap(groups):
    values=[mean(v) for v in groups.values()]
    rng=random.Random(108)
    samples=[]
    for _ in range(20000):
        weights=[rng.expovariate(1) for _ in values]
        samples.append(sum(x*w for x,w in zip(values,weights))/sum(weights))
    samples.sort()
    return {"families":len(values),"mean_delta":mean(values),
            "central_95":[samples[500],samples[19499]],"probability_positive":sum(s>0 for s in samples)/len(samples)}

scores = {name: sum(outcomes[op][name]["wins"] for op in valid_opponents) for name in data}
qualifies = all(scores[names[0]]-scores[name]>=5 for name in ("v109",names[1]))
qualifies &= all(outcomes[op][names[0]]["wins"]>=outcomes[op]["v109"]["wins"]-2 for op in valid_opponents)
qualifies &= outcomes["live-v109"][names[0]]["wins"]>=15
qualifies &= not any(block[names[0]]["faults"] for block in outcomes.values())

torch.set_num_threads(2)
rng = np.random.default_rng(109)
keys = ("h0","camps","present","valid","vslot")
sampled=[]
# Later original balanced batches are disjoint from the 32 training games of both compared checkpoints.
for cycle in range(1,5):
    with np.load(training/f"cycle{cycle}/data/data.npz",allow_pickle=False) as z:
        ix=np.sort(rng.choice(len(z["action"]),4096,replace=False))
        sampled.append({k:torch.from_numpy(z[k][ix]) for k in keys})
d={k:torch.cat([s[k] for s in sampled]) for k in keys}
picks={}
for name,header in headers.items():
    text=header.read_text()
    model=NativeUpper(*(values(text,k,True) for k in ("kT_W1_TQ","kT_b1Q","kP_target_qW_TQ",
                      "kP_target_qbQ","kP_target_kWQ","kP_target_kbQ","kP_target_EQ")))
    with torch.no_grad():
        logits,_=model(d["h0"],d["camps"],d["present"])
        logits=logits.double()
        row=torch.arange(len(logits))
        logits[row,d["vslot"]]+=2
        logits.masked_fill_(~d["valid"],-torch.inf)
        best,index=logits.max(dim=1)
        picks[name]=torch.where(logits[row,d["vslot"]]==best,d["vslot"],index)

print(json.dumps({
    "scope": "Fixed deterministic release builds. Reused 14-map development panel, both sides, with three exact opponent binaries and direct comparison. No held-out or ladder claim.",
    "gate":json.loads((root/"prior32-development-gate.json").read_text()),
    "qualifies_for_confirmation":bool(qualifies),
    "shared_training_data_sha256":metadata["data_sha256"],
    "training_receipts":train_receipts,
    "engine_build_sha256":metadata["engine_sha256"],
    "artifacts":artifacts,
    "matchups":outcomes,
    "third_party_wins":scores,
    "paired_family_effects":{name:bootstrap(g) for name,g in family_delta.items()},
    "greedy_replay":{"states":len(picks["v109"]), "scope":"Frozen states from subsequent training batches, not independent matches.",
        "flip_rates_vs_v109":{name:float((p!=picks["v109"]).double().mean()) for name,p in picks.items() if name!="v109"},
        "disagreement_between_updates":float((picks[names[0]]!=picks[names[1]]).double().mean())},
},indent=2))
