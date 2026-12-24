"""The loop: fetch games -> analyse -> pick the next change from the biggest loss cause -> build -> local gate -> paired platform test -> promote or restore -> record what was learned -> again. No AI tokens. Stops at agent2/auto/STOP; stops platform actions if the login has ended (writes NEEDS_LOGIN).
Candidates come from data/queue.json first (people, the daily AI step, the RL cycle), then from the option catalogue by cause. usage (project root): python -P agent2/auto/loop.py [--once] [--no-platform]"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
import analyse, experiment, fetch

# what each option is expected to help; priors update from results (analyse.py cause_prior)
OPTIONS = [
    ("no waiting", 1, ["farm_speed"]), ("camp safety", 4, ["camp_deaths", "bags_lost"]), ("Marcella funnel", 8, ["gold_engine"]), ("Marcella carry items", 16, ["early_fights", "gold_engine"]),
    ("late Bruiser", 32, ["early_fights", "late_collapse"]), ("margin 4", 128, ["farm_speed"]), ("Vesper funnel", 1024, ["gold_engine"]), ("protected Marcella", 2048, ["bags_lost", "camp_deaths"]),
    ("no poorest", 4096, ["gold_engine"]), ("bank at 45", 8192, ["bags_lost", "slow_banking"]), ("top-team draft", 16384, ["gold_engine", "early_fights"]),
]
START = dict(name="nnm4", weights="agent2/student_i2m_w.h", s3=14377, s4=12297, s5=14377, clfs=9, label="nnm4: nnfinal + fuel parts")


def tested():
    return {e.get("key") for e in read_jsonl("ledger.jsonl")}


def key(c):
    return f"{c.get('weights', '')}|{c.get('s3')}|{c.get('s4')}|{c.get('s5')}|{c.get('clfs', 9)}|{c.get('src', '')}"


def propose(rep, st):
    q = load("queue.json", [])
    done = tested()
    while q:
        c = q.pop(0)
        save("queue.json", q)
        if key(c) not in done:
            return c
    base = st.get("base", START)
    prior = rep.get("cause_prior", {})
    weight = dict(rep.get("cause_rank", []))
    cands = []
    for label, bit, causes in OPTIONS:
        for size in ("s3", "s4", "s5"):
            cur = base[size]
            new = cur ^ bit  # switch it on, or off if it is on
            if bit == 128 and cur & 256:
                continue
            c = dict(base, **{size: new}, name=f"au{base['s3']}_{base['s4']}_{base['s5']}_{size}{bit}"[:40], causes=causes, label=f"{'+' if new & bit else '-'}{label} on {size[1]}-pick")
            c.pop("src", None)
            if key(c) in done:
                continue
            gain = sum(weight.get(x, 0.5) * prior.get(x, 0.5) for x in causes)
            share = {"s3": 0.17, "s4": 0.21, "s5": 0.62}[size]
            cands.append((gain * share * (1.0 if new & bit else 0.5), c))
    cands.sort(key=lambda t: -t[0])
    return cands[0][1] if cands else None


def rollback_check(st):
    """After a promotion: if ranked results since then are clearly below what the rating gap predicts, go back."""
    p = st.get("promotion")
    if not p:
        return st
    G = [g for g in read_jsonl("games.jsonl") if g.get("own") and g["kind"] == "ranked" and g["at"] >= p["at"]]
    r = e = n = 0
    for g in G:
        u = [t for t in g["teams"] if t["us"]]
        o = [t for t in g["teams"] if not t["us"]]
        if u and o and u[0].get("result") in ("win", "loss") and o[0].get("rating") and u[0].get("rating"):
            n += 1
            r += u[0]["result"] == "win"
            e += 1 / (1 + 10 ** ((o[0]["rating"] - p["rating"]) / 400))
    if n >= CFG["rollback_min_games"]:
        z = (r - e) / math.sqrt(max(1.0, n * 0.25))
        log(f"ranked since promotion of v{p['version']}: {r}/{n}, expected {e:.1f}, z {z:+.2f}")
        if z < CFG["rollback_z"]:
            log(f"rolling back to v{p['previous']}")
            experiment.activate(p["previous"])
            append_jsonl("ledger.jsonl", [dict(type="rollback", version=p["version"], z=round(z, 2), n=n, key=p.get("key"))])
            st["champion"], st["base"] = p["previous"], p.get("previous_base", START)
            st["promotion"] = None
        elif n >= 3 * CFG["rollback_min_games"]:
            st["promotion"] = None
    return st


def cycle(platform=True):
    st = load("state.json", {})
    fetch.run()
    rep = analyse.run()
    if not platform:
        return
    st = rollback_check(st)
    live, d = live_version()
    if not st.get("champion"):
        st["champion"] = live
    if live != st["champion"]:
        log(f"the team changed the live bot to v{live}: treating it as the new champion")
        st["champion"], st["promotion"] = live, None
    save("state.json", st)
    if experiment.team_busy(d):
        log("the team changed its bot recently: waiting before swapping it")
        return
    today = time.strftime("%Y-%m-%d")
    if st.get("promo_day") == today and st.get("promos", 0) >= CFG["max_promotions_per_day"]:
        log("today's promotion is done: only collecting games")
        return
    c = propose(rep, st)
    if not c:
        log("nothing left to try: waiting for the daily step or the RL cycle")
        return
    log(f"next: {c['name']}: {c.get('label')}")
    if not experiment.build(c):
        append_jsonl("ledger.jsonl", [dict(type="build_failed", key=key(c), name=c["name"])])
        log(f"{c['name']}: build failed")
        return
    ref = "nnm4" if c["name"] != "nnm4" else "nnfinal"
    loc, n = experiment.local_score(c["name"], [ref, "nnm4n1" if ref == "nnm4" else "nnm4n2"])
    log(f"{c['name']}: local {loc:.1f}% over {n} games against {ref}")
    if loc < CFG["local_floor"]:
        append_jsonl("ledger.jsonl", [dict(type="ab", key=key(c), name=c["name"], label=c.get("label"), causes=c.get("causes", []), local=round(loc, 1), gain=None, verdict="stopped by local gate")])
        return
    base = experiment.baseline(st["champion"])
    if not base or stopped():
        return
    ab = experiment.platform_ab(c, st["champion"], base)
    if not ab or ab.get("invalid"):
        return
    z = ab["gain"] / max(0.5, ab["se"])
    win = ab["n"] >= CFG["ab_min_games"] and ab["gain"] >= CFG["promote_min_gain"] and z >= CFG["promote_min_z"]
    append_jsonl("ledger.jsonl", [dict(type="ab", key=key(c), name=c["name"], label=c.get("label"), causes=c.get("causes", []), local=round(loc, 1), gain=ab["gain"], se=ab["se"], n=ab["n"], version=ab["version"], champion=st["champion"], verdict="promoted" if win else "rejected", at=time.strftime("%Y-%m-%d %H:%M"))])
    if win:
        experiment.activate(ab["version"])
        L = load("ladder.json", [])
        me = next((t for t in L if t["teamId"].startswith(US)), {"rating": 2000})
        st = load("state.json", {})
        st["promotion"] = dict(version=ab["version"], previous=st["champion"], previous_base=st.get("base", START), at=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), rating=me["rating"], key=key(c))
        st["champion"], st["base"] = ab["version"], {k: c[k] for k in c if k not in ("causes", "label")}
        st["promos"] = st.get("promos", 0) + 1 if st.get("promo_day") == today else 1
        st["promo_day"] = today
        save("state.json", st)
        log(f"PROMOTED {c['name']} as v{ab['version']}: {c.get('label')}")
    analyse.run()


if __name__ == "__main__":
    a = sys.argv[1:]
    platform = "--no-platform" not in a
    while not stopped():
        try:
            cycle(platform)
        except LoginExpired as e:
            open(os.path.join(AUTO, "NEEDS_LOGIN"), "w").write(str(e))
            log("the platform login has ended: run cambc login. Stopping.")
            break
        except Exception as e:
            import traceback
            log("cycle error: " + traceback.format_exc()[-600:])
        if "--once" in a:
            break
        time.sleep(CFG["cycle_sleep_seconds"])
    log("loop ended")
