"""Fit a frozen terminal-outcome baseline from state preceding a decision."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

metrics = {"gems": 150.0, "earnedGold": 3000.0, "deaths": -6.0}
opponent_names = ("v92", "native", "live108", "nnfinal", "upper5", "decrest", "khiri", "wardens")


def fold(family):
    return int.from_bytes(sha256(family.encode()).digest()[:2], "big") % 5


def match_index(batch):
    raw = batch/"raw"
    plan = json.loads((raw/"plan.json").read_text())
    map_hashes = {m["file"]:m["sha256"] for m in plan["maps"]}
    runs = json.loads((raw/"results.json").read_text())["games"]
    return {(map_hashes[r["map"]],r["opponent"],r["side"]): raw/(r["directory"]+".json") for r in runs}


def state_features(stats, side, opponent, decision_rounds):
    # Use the previous completed round, never data from later in the decision round.
    times = np.maximum(0,np.asarray(decision_rounds,dtype=int)-1)
    a,b = ("teamA","teamB") if side == "A" else ("teamB","teamA")
    columns = {k:np.zeros(len(times),dtype=float) for k in ("submittedGems",*metrics)}
    def at(series):
        ends = np.cumsum([r["duration"] for r in series["runs"]])
        assert len(ends) and ends[-1] == series["sampleCount"] and times.max()<ends[-1]
        return np.asarray([float(r["value"]) for r in series["runs"]])[np.searchsorted(ends,times,side="right")]
    for s in stats["teamTimelines"]:
        if s["metric"] == "submittedGems":
            columns["submittedGems"] += at(s) * (1 if s["owner"] == a else -1)
    for s in stats["championTimelines"]:
        if s["metric"] in metrics:
            team = s["owner"]["team"]
            assert team in (a,b)
            columns[s["metric"]] += at(s) * (1 if team == a else -1)
    return np.column_stack([
        np.ones(len(times)), times/2000, np.full(len(times),side=="A"),
        np.clip(columns["submittedGems"]/250, -8, 8),
        *(np.clip(columns[k]/scale,-8,8) for k,scale in metrics.items()),
        *(np.full(len(times),opponent==name) for name in opponent_names),
    ])


def prediction(coefficients, features):
    return 2/(1+np.exp(-np.clip(features@coefficients,-12,12)))-1


def fit(root):
    samples = defaultdict(list)
    validation = []
    training = root/"runs/live-v108-learning01"
    for i in range(32):
        batch = training/f"cycle{i}"
        meta = json.loads((batch/"data/manifest.json").read_text())
        index = match_index(batch)
        for ep in meta["episodes"]:
            stats = json.loads(index[(ep["map_sha256"],ep["opponent"],ep["side"])].read_text())
            assert stats["match"]["engineBuildHash"] == meta["engine_sha256"]
            rounds = [t for t in range(100,1100,100) if t<stats["match"]["roundsCompleted"]]
            if not rounds:
                continue
            features = state_features(stats, ep["side"],ep["opponent"],rounds)
            outcomes = np.full(len(rounds),(ep["outcome"]+1)/2)
            samples[fold(ep["family"])].append((features,outcomes,np.full(len(rounds),1/len(rounds))))
    models = {}
    for held,validation_games in samples.items():
        x,y,w = [np.concatenate(v) for v in zip(*(g for f,rr in samples.items() if f!=held for g in rr))]
        beta = np.zeros(x.shape[1])
        ridge = np.diag([1e-3]+[4.]*(len(beta)-1))
        for _ in range(15):
            p=(prediction(beta,x)+1)/2
            gradient=x.T@((p-y)*w)+ridge@beta
            hessian=(x.T*(w*p*(1-p)))@x+ridge
            delta=np.linalg.solve(hessian,gradient)
            beta-=delta
            if np.linalg.norm(delta)<1e-7:
                break
        models[held]=beta
        xv,yv,wv=[np.concatenate(v) for v in zip(*validation_games)]
        p=(prediction(beta,xv)+1)/2
        validation.append({
            "fold":held,"games":len(validation_games),
            "held_family_brier":float(np.average((p-yv)**2,weights=wv)),
            "constant_half_brier":float(np.average((.5-yv)**2,weights=wv)),
        })
    return models,validation


if __name__ == "__main__":
    root=Path(__file__).resolve().parents[1]
    models,validation=fit(root)
    with (root/"race-control/state-value-prior.json").open("x") as out:
        json.dump({
            "models":{k:v.tolist() for k,v in models.items()},
            "validation":validation,
            "features":"Opponent, side, previous-round time, banked and carried gem lead, earned-gold lead and death lead.",
            "provenance":"Earlier engine-3 v109-derived 1024-game archive, game-equal checkpoint weight. Each model excludes all games in the predicted map-family fold. Used only during training.",
        },out,indent=2)
    print(json.dumps(validation,indent=2))
