"""Summarize fixed action-coverage targets without treating them as holdout results."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
from statistics import mean

root = Path(__file__).resolve().parent
def read(run,arm):
    folder = root/run
    plan = json.loads((folder/"plan.json").read_text())
    rows = [json.loads(line) for line in (folder/"games.jsonl").read_text().splitlines()]
    assert len(rows) == len(plan["pairs"])*len(plan["maps"])*2
    data = {}
    for r in rows:
        if r["arm"] != arm:
            continue
        k = r["opponent"],r["map"],r["side"]
        assert k not in data
        data[k] = r
    return plan,data

ref_plan, controls = read("strategy-attribution","v108")
x3_plan, x3 = read("x3-economy-calibration","v108")
control = {k:v for k,v in (controls|x3).items() if k[0] in ("nnfinal","v92","x3-economy")}
data = {"v109":control}
plans = {}
base_src = root/"v108-baseline-preflight/bots/submission/src"
calibration = json.loads((root/"target-margin-calibration.json").read_text())
for name in ("lower","higher"):
    source = root/f"target-margin-{name}/bots/submission/src"
    assert {p.name for p in source.iterdir()} == {p.name for p in base_src.iterdir()}
    assert {p.name for p in base_src.iterdir() if p.read_bytes()!=(source/p.name).read_bytes()} == {"common.h"}
    expected = f"#define JD_NATIVE_BONUS {calibration['chosen'][name]['bonus']}".encode()
    assert (base_src/"common.h").read_bytes().replace(b"#define JD_NATIVE_BONUS 2.0",expected) == (source/"common.h").read_bytes()
    plan, data[name] = read(f"target-margin-{name}-dev","candidate")
    plans[name] = plan
    assert sha256((root/f"target-margin-{name}/candidate.wasm").read_bytes()).hexdigest() == plan["artifacts"]["candidate"]
    for ref in (ref_plan,x3_plan):
        assert all(plan[k]==ref[k] for k in ("maps","fuel","rounds","economy_metrics"))
        assert plan["artifacts"]["v108"]==ref["artifacts"]["v108"]
    for opponent in ("nnfinal","v92","x3-economy"):
        assert plan["artifacts"][opponent]==(x3_plan if opponent=="x3-economy" else ref_plan)["artifacts"][opponent]
    assert plan["artifacts"]["live-v109"] == plan["artifacts"]["v108"]
    assert control.keys()=={k for k in data[name] if k[0]!="live-v109"}
    assert all(control[k]["seed"]==data[name][k]["seed"] for k in control)

outcomes=defaultdict(lambda:defaultdict(Counter))
for name,rows in data.items():
    for k,r in rows.items():
        outcomes[k[0]][name].update(games=1,wins=r["score"]==1,draws=r["score"]==.5,
                                      faults=sum(r["faults"].values()))

def effect(candidate):
    groups=defaultdict(list)
    for k,r in control.items():
        groups[r["family"]].append(data[candidate][k]["score"]-r["score"])
    values=[mean(v) for v in groups.values()]
    rng=random.Random(109)
    samples=[]
    for _ in range(20000):
        weights=[rng.expovariate(1.0) for _ in values]
        samples.append(sum(x*w for x,w in zip(values,weights))/sum(weights))
    samples.sort()
    return {"families":len(values),"delta":mean(values),"central_95":[samples[500],samples[19499]],
            "probability_positive":sum(s>0 for s in samples)/len(samples)}

qualifies=[]
for n in ("lower","higher"):
    deltas=[v[n]["wins"]-v["v109"]["wins"] for k,v in outcomes.items() if k!="live-v109"]
    if sum(deltas)>=5 and min(deltas)>=-2 and outcomes["live-v109"][n]["wins"]>=15 and all(
        v[n]["faults"]==0 for v in outcomes.values()):
        qualifies.append(n)

print(json.dumps({
    "engine_build_sha256":"96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd",
    "scope": "Development only. Exact v109 weights, changing the handcrafted-choice bonus in its deployed native selector.",
    "gate":json.loads((root/"target-margin-gate.json").read_text()),
    "calibration":calibration,"plans":plans,
    "matchups":outcomes,
    "paired_map_family_effect":{n:effect(n) for n in ("lower","higher")},
    "qualifies_for_confirmation":qualifies,
},indent=2))
