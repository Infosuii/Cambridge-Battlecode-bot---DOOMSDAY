"""Step 2: the analysis agent. No AI tokens: statistics on all games so far, recomputed every run, so it gets sharper with every game and with our rating.
- Opponent bands by rating gap, so what matters at higher ratings is measured separately, and the bands move as we climb.
- Win model per band (ridge logistic on our-minus-their differences at rounds 100, 300, 600): which difference explains wins, in win points per standard deviation.
- Loss causes: thresholds are not fixed, they are set from how winners and losers differ in this band's own games.
- Compared to the top teams' games: where we stand against the level we want to reach.
- Experience: every experiment's result (ledger.jsonl) updates how much a cause or an option is trusted, and how far local tests predict the platform.
Output: data/report.json, and data/brief.md, kept short for a daily AI read. usage: python -P agent2/auto/analyse.py"""
import collections, json, math, os, time
import numpy as np
sys_path_fix = __import__("sys").path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *

R = {50: 0, 100: 1, 200: 2, 300: 3, 400: 4, 600: 5, 800: 6}
FEATS = [("gold", "earned"), ("gems", "collec"), ("bank", "submit"), ("kills", "kills"), ("deaths", "deaths"), ("mon", "monste"), ("dmg", "champi")]
CAUSES = {
    "early_fights": "lose fights before round 300 (deaths and damage)",
    "farm_speed": "slower farming (monster damage)",
    "gold_engine": "less gold for the same farming",
    "bags_lost": "gems lost when dying",
    "late_collapse": "level or ahead at round 600, then lost",
    "camp_deaths": "deaths to camps",
    "slow_banking": "gems collected but not banked in time",
}


def pair(g):
    u = [t for t in g["teams"] if t["us"]]
    o = [t for t in g["teams"] if not t["us"]]
    return (u[0], o[0]) if u and o else (None, None)


def diff(u, o, k, r):
    return u["s"][k][R[r]] - o["s"][k][R[r]]


def causes_of(u, o, q):
    """Which causes apply in this game; q holds per-band scales (standard deviations in this band's games)."""
    c = []
    if diff(u, o, "deaths", 200) >= 1 and diff(u, o, "champi", 200) < -0.5 * q["dmg200"]:
        c.append("early_fights")
    if diff(u, o, "monste", 300) < -0.5 * q["mon300"]:
        c.append("farm_speed")
    if diff(u, o, "earned", 300) < -0.5 * q["gold300"] and abs(diff(u, o, "monste", 300)) <= 0.5 * q["mon300"]:
        c.append("gold_engine")
    if u["s"]["lost"] - o["s"]["lost"] > max(100, 0.5 * q["lost"]):
        c.append("bags_lost")
    if diff(u, o, "submit", 600) >= 0 and diff(u, o, "earned", 600) >= -0.25 * q["gold600"]:
        c.append("late_collapse")
    if u["s"]["camp"] - o["s"]["camp"] >= 2:
        c.append("camp_deaths")
    if u["s"]["collec"][-1] - u["s"]["submit"][-1] > 250:
        c.append("slow_banking")
    return c


def fit(X, y, l2=2.0, it=40):
    w = np.zeros(X.shape[1] + 1)
    A = np.c_[X, np.ones(len(X))]
    for _ in range(it):
        p = 1 / (1 + np.exp(-A @ w))
        H = (A * (p * (1 - p))[:, None]).T @ A + l2 * np.eye(A.shape[1])
        w -= np.linalg.solve(H, A.T @ (p - y) + l2 * np.r_[w[:-1], 0.0])
    return w


def run():
    G = [g for g in read_jsonl("games.jsonl") if g.get("own")]
    L = load("ladder.json", [])
    me = next((t for t in L if t["teamId"].startswith(US)), {"rating": 2000, "rank": None})
    ledger = read_jsonl("ledger.jsonl")
    bands = [("far above", 150, 9999), ("above", 40, 150), ("level", -40, 40), ("below", -9999, -40)]
    rep = dict(at=time.strftime("%Y-%m-%d %H:%M"), rating=me.get("rating"), rank=me.get("rank"), games=len(G), bands={})
    recent = [g for g in G if g["at"] >= time.strftime("%Y-%m-%dT", time.gmtime(time.time() - 7 * 86400))]
    tot = collections.Counter()
    for name, lo, hi in bands:
        B = []
        for g in recent:
            u, o = pair(g)
            if u and o and o.get("rating") is not None and lo <= o["rating"] - me["rating"] < hi and u.get("result") in ("win", "loss"):
                B.append((g, u, o))
        if len(B) < 20:
            rep["bands"][name] = dict(games=len(B))
            continue
        y = np.array([1.0 if u["result"] == "win" else 0.0 for _, u, _ in B])
        cols, names = [], []
        for r in (100, 300, 600):
            for label, k in FEATS:
                cols.append([diff(u, o, k, r) for _, u, o in B])
                names.append(f"{label}@{r}")
        X = np.array(cols, dtype=float).T
        sd = X.std(0) + 1e-6
        w = fit(X / sd, y)
        pts = {n: round(100 * float(w[i]) * 0.25, 1) for i, n in enumerate(names)}
        std = lambda k, r: float(np.std([diff(u, o, k, r) for _, u, o in B])) + 1e-6
        q = dict(dmg200=std("champi", 200), mon300=std("monste", 300), gold300=std("earned", 300), gold600=std("earned", 600), lost=float(np.std([u["s"]["lost"] - o["s"]["lost"] for _, u, o in B])) + 1e-6)
        cw, cl = collections.Counter(), collections.Counter()
        for g, u, o in B:
            for c in causes_of(u, o, q):
                (cw if u["result"] == "win" else cl)[c] += 1
        W, Lo = int(y.sum()), int(len(y) - y.sum())
        ca = {}
        for c in CAUSES:
            pl, pw = cl[c] / max(1, Lo), cw[c] / max(1, W)
            ca[c] = dict(in_losses=round(100 * pl), in_wins=round(100 * pw), lift=round(100 * (pl - pw)))
            tot[c] += max(0.0, pl - pw) * len(B) * (1.5 if name in ("far above", "above") else 1.0)
        mp = collections.defaultdict(lambda: [0, 0])
        for g, u, _ in B:
            mp[g["map"]][0] += u["result"] == "win"
            mp[g["map"]][1] += 1
        rep["bands"][name] = dict(games=len(B), win=round(100 * y.mean(), 1), causes=ca, top_factors=sorted(pts.items(), key=lambda kv: -abs(kv[1]))[:6],
                                  worst_maps=sorted([(k, f"{v[0]}/{v[1]}") for k, v in mp.items() if v[1] >= 3], key=lambda kv: int(kv[1].split("/")[0]) / int(kv[1].split("/")[1]))[:6])
    # against the level we want: the top teams' own games
    Top = [g for g in read_jsonl("games.jsonl") if not g.get("own")]
    if Top:
        t = collections.Counter()
        n = 0
        for g in Top:
            for x in g["teams"]:
                if x.get("rank") and x["rank"] <= CFG["fetch_top_teams"]:
                    n += 1
                    for k in ("earned", "monste", "submit", "deaths", "champi"):
                        for r in (100, 300):
                            t[k, r] += x["s"][k][R[r]]
        o = [pair(g)[0] for g in recent if pair(g)[0]]
        cmp_ = {}
        for k in ("earned", "monste", "submit", "deaths", "champi"):
            for r in (100, 300):
                cmp_[f"{k}@{r}"] = (round(sum(u["s"][k][R[r]] for u in o) / max(1, len(o)), 1), round(t[k, r] / max(1, n), 1))
        rep["vs_top"] = dict(top_team_games=n, ours_vs_top=cmp_)
    # picks: ours against the top teams', by team size
    pk = {"us": collections.defaultdict(collections.Counter), "top": collections.defaultdict(collections.Counter)}
    for g in read_jsonl("games.jsonl"):
        for x in g["teams"]:
            if x.get("picks"):
                who = "us" if x["us"] else ("top" if (x.get("rank") or 999) <= CFG["fetch_top_teams"] else None)
                if who:
                    pk[who][len(x["picks"])].update(x["picks"])
                    pk[who][len(x["picks"])]["n"] += 1
    rep["picks"] = {w: {str(s): {str(c): round(100 * v / max(1, cnt["n"])) for c, v in cnt.most_common(8) if c != "n"} for s, cnt in d.items()} for w, d in pk.items()}
    # experience: experiments so far
    exp = [e for e in ledger if e.get("type") == "ab"]
    by = collections.defaultdict(lambda: [1.0, 1.0])
    for e in exp:
        for c in e.get("causes", []):
            by[c][0 if e.get("gain", 0) >= CFG["promote_min_gain"] else 1] += 1
    rep["cause_prior"] = {c: round(v[0] / sum(v), 2) for c, v in by.items()}
    pairs = [(e["local"], e["gain"]) for e in exp if e.get("local") is not None and e.get("gain") is not None]
    if len(pairs) >= 4:
        a = np.array(pairs)
        rep["local_predicts_platform"] = round(float(np.corrcoef(a[:, 0], a[:, 1])[0, 1]), 2)
    rep["cause_rank"] = sorted(((c, round(v, 1)) for c, v in tot.items()), key=lambda kv: -kv[1])
    save("report.json", rep)
    # the brief: short on purpose
    b = [f"# Brief {rep['at']}: rank {rep['rank']}, rating {round(rep['rating'] or 0)}, {len(G)} own games"]
    for name, _, _ in [(x[0], 0, 0) for x in bands]:
        d = rep["bands"].get(name, {})
        if "win" in d:
            top = sorted(d["causes"].items(), key=lambda kv: -kv[1]["lift"])[:3]
            b.append(f"- {name}: {d['games']} games, win {d['win']}%. Causes (share of losses vs wins): " + "; ".join(f"{c} {v['in_losses']}/{v['in_wins']}" for c, v in top) + ". Factors: " + ", ".join(f"{k} {v:+}" for k, v in d["top_factors"][:3]))
    b.append("Biggest causes overall: " + ", ".join(f"{c} ({v})" for c, v in rep["cause_rank"][:4]))
    if "vs_top" in rep:
        b.append("Ours / top teams: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in rep["vs_top"]["ours_vs_top"].items() if k.endswith("@300")))
    if rep.get("local_predicts_platform") is not None:
        b.append(f"Local gain vs platform gain correlation so far: {rep['local_predicts_platform']}")
    for e in exp[-5:]:
        b.append(f"- tested {e.get('name')}: platform {e.get('gain')} +- {e.get('se')} over {e.get('n')} games, local {e.get('local')}: {e.get('verdict')}")
    with open(os.path.join(DATA, "brief.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(asc(x) for x in b) + "\n")
    log(f"analyse: {len(G)} own games, top causes {rep['cause_rank'][:3]}")
    return rep


if __name__ == "__main__":
    run()
    print(open(os.path.join(DATA, "brief.md")).read())
