"""Measure the stochastic terminal-return gradient with a frozen opponent prior."""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import torch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "native_pointer_reference"))
from export_query import values
from qat_upper import NativeUpper
from state_value_prior import fold, match_index, prediction, state_features

parser = argparse.ArgumentParser()
parser.add_argument("--state-prior", type=Path)
args = parser.parse_args()
state_prior = json.loads(args.state_prior.read_text()) if args.state_prior else None

torch.set_num_threads(2)
rng = np.random.default_rng(109)
prior_batches = [root / f"runs/live-v108-learning01/cycle{i}/data/manifest.json" for i in range(32)]
prior_episodes = [ep for p in prior_batches for ep in json.loads(p.read_text())["episodes"]]
assert len(prior_episodes) == len({ep["key"] for ep in prior_episodes}) == 1024
engine = "96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd"
cohorts = {
    "archived mix": [root / f"runs/live-v108-learning01/cycle{i}" for i in (0, 8, 16, 24, 31)],
    "balanced mix": [root / f"runs/v109-balanced160/cycle{i}" for i in range(5)],
}
max_rows = 384
weights = ("kT_W1_TQ", "kT_b1Q", "kP_target_qW_TQ", "kP_target_qbQ",
           "kP_target_kWQ", "kP_target_kbQ", "kP_target_EQ")
weak = {"decrest", "khiri", "wardens"}

def prior(opponent, side, family):
    # Estimate from other map families and earlier independent episodes.
    # Center on the opponent, then shrink side-specific estimates toward that mean.
    samples = [e for e in prior_episodes if e["opponent"] == opponent and e["family"] != family]
    center = sum(e["outcome"] for e in samples)/(len(samples)+8)
    on_side = [e["outcome"] for e in samples if e["side"] == side]
    return (sum(on_side)+16*center)/(len(on_side)+16)

def rows_for_batch(batch):
    p = batch/"data"
    meta = json.loads((p/"manifest.json").read_text())
    assert meta["engine_sha256"] == engine
    with (p/"data.npz").open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == meta["data_sha256"]
    header = (batch/"raw/policy_header.h").read_text()
    model = NativeUpper(*(values(header, key, True) for key in weights))
    params = (model.query_w, model.query_bias, model.trunk_w, model.trunk_bias)
    keys = ("h0", "camps", "present", "valid", "vslot", "action", "old_logp", "game", "engine_round")
    stats_index = match_index(batch) if state_prior else None
    with np.load(p/"data.npz", allow_pickle=False) as data:
        d = {k:data[k] for k in keys}
    for game, ep in enumerate(meta["episodes"]):
        indices = np.flatnonzero(d["game"] == game)
        assert len(indices) == ep["rows"] > 0
        picked = np.sort(rng.choice(indices, min(max_rows,len(indices)), replace=False))
        samples = {k:torch.from_numpy(v[picked]) for k,v in d.items() if k != "game"}
        model.zero_grad(set_to_none=True)
        logits, _ = model(samples["h0"], samples["camps"], samples["present"])
        logits = logits.double()
        rr = torch.arange(len(logits))
        logits[rr,samples["vslot"]] += meta["v92_bonus"]
        logits.masked_fill_(~samples["valid"], -torch.inf)
        lp = torch.log_softmax(logits/meta["temperature"],dim=1)[rr,samples["action"]]
        assert (lp-samples["old_logp"]).abs().max().item() < 2e-4
        scale = len(indices)/len(picked)
        g = torch.autograd.grad(lp.sum()*scale, params, retain_graph=bool(state_prior))
        gradient = torch.cat([v.flatten() for v in g]).detach().double().numpy()
        assert np.isfinite(gradient).all()
        outcome = ep["outcome"]
        baseline = prior(ep["opponent"], ep["side"], ep["family"])
        state_gradient = state_mse = None
        if state_prior:
            stats = json.loads(stats_index[(ep["map_sha256"], ep["opponent"], ep["side"])].read_text())
            features = state_features(stats, ep["side"], ep["opponent"], samples["engine_round"].numpy())
            coefficients = np.asarray(state_prior["models"][str(fold(ep["family"]))])
            advantage = outcome - prediction(coefficients, features)
            g = torch.autograd.grad((lp*torch.from_numpy(advantage)).sum()*scale, params)
            state_gradient = torch.cat([v.flatten() for v in g]).detach().double().numpy()
            assert np.isfinite(state_gradient).all()
            state_mse = float(np.mean(advantage**2))
        yield ep, gradient*outcome, gradient*(outcome-baseline), baseline, len(picked), state_gradient, state_mse

def summarize(rows):
    labels, raw, centered, expected, sampled, state, mse = zip(*rows)
    raw, centered = np.stack(raw), np.stack(centered)
    raw_center, new_center = raw.mean(0), centered.mean(0)
    rmag, cmag = np.linalg.norm(raw_center), np.linalg.norm(new_center)
    outcomes = np.array([ep["outcome"] for ep in labels])
    result = {
        "games": len(labels), "sampled_decisions": sum(sampled),
        "outcomes": dict(Counter(outcomes.tolist())),
        "mean_frozen_prior": float(np.mean(expected)),
        "mean_squared_terminal_advantage_zero": float(np.mean(outcomes**2)),
        "mean_squared_terminal_advantage_prior": float(np.mean((outcomes-expected)**2)),
        "zero_baseline_gradient_variance": float(raw.var(0,ddof=1).sum()),
        "prior_baseline_gradient_variance": float(centered.var(0,ddof=1).sum()),
        "gradient_sum_norm_zero": float(rmag),
        "gradient_sum_norm_prior": float(cmag),
        "mean_gradient_cosine": float(np.dot(raw_center,new_center)/(rmag*cmag)) if rmag and cmag else None,
    }
    if state_prior:
        state = np.stack(state)
        state_center = state.mean(0)
        smag = np.linalg.norm(state_center)
        result.update(
            state_baseline_gradient_variance=float(state.var(0,ddof=1).sum()),
            state_baseline_mean_squared_advantage=float(np.mean(mse)),
            mean_gradient_cosine_state_vs_zero=float(np.dot(raw_center,state_center)/(rmag*smag))
            if rmag and smag else None,
        )
    return result

results = {}
for name,batches in cohorts.items():
    rows = []
    for b in batches:
        rows.extend(rows_for_batch(b))
        print(f"{name}: {len(rows)} games",flush=True)
    splits = defaultdict(list)
    for row in rows:
        ep = row[0]
        splits[ep["opponent"]].append(row)
    results[name] = {
        "all": summarize(rows),
        "competitive_subset": summarize([r for r in rows if r[0]["opponent"] not in weak]),
        "by_opponent": {op:summarize(v) for op,v in splits.items() if len(v)>1},
    }

report = {
    "scope": "Sampled stochastic score-function gradient on previously collected engine-3 training games. No new updates or ladder claims.",
    "data": {k:[str(p.relative_to(root)) for p in v] for k,v in cohorts.items()},
    "sample": "Uniform up to 384 logged decisions per game, multiplied by row_count/sample_count to estimate the summed game gradient. Replay sampled probabilities before measuring.",
    "prior": "Opponent and side terminal-outcome mean estimated from the earlier 1024-game archive, excluding the target map family. Unknown opponents default to zero. Prior is fixed per setup and independent of actions.",
    "limits": "Within-game subsampling adds noise, and related setups and game states remain correlated. The action-independent prior is a variance-reduction test. It does not increase weight on close games or prove an Elo gain.",
    "results": results,
}
if state_prior:
    report["state_prior"] = state_prior
out = root/"race-control"/("state-terminal-gradient-audit.json" if state_prior else "terminal-gradient-audit.json")
with out.open("x") as f:
    json.dump(report,f,indent=2)
    f.write("\n")
