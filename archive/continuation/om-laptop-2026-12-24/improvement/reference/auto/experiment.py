"""Step 3: try a change. Build, local gate, then a paired platform test: the candidate replays the champion's baseline groups (same opponent version through --source-group, same maps, same sides), so only our bot differs. Promotes on a clear win, otherwise puts the champion back. Everything it does on the platform goes to data/actions.log."""
import json, math, os, random, re, shutil, time
__import__("sys").path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *


def bot_built(name):
    return os.path.exists(os.path.join(V4, "bots", name, ".cambc", "build-release", "bot.wasm"))


def build(c):
    """c: name, weights, s3, s4, s5, clfs, extra (flags), src (a source folder instead of building from flags)"""
    if bot_built(c["name"]):
        return True
    if c.get("src"):
        d = os.path.join(V4, "bots", c["name"])
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        shutil.copytree(c["src"], os.path.join(d, "src"))
        r = cli("build", f"bots/{c['name']}", "--release", tries=1)
        return r.returncode == 0
    flags = CFG["base_flags"].split() + [f"A2_CFG_S3={c['s3']}", f"A2_CFG_S4={c['s4']}", f"A2_CFG_S5={c['s5']}", f"CLFS={c.get('clfs', 9)}"] + c.get("extra", [])
    r = py(os.path.join(LAB, "nn_mkbot.py"), c["name"], c.get("weights", "agent2/student_i2m_w.h"), *flags)
    return "built" in r.stdout


def local_score(name, opps):
    """wins against local reference bots on all pool maps, both sides: the local gate"""
    p = os.path.join(DATA, "local.tsv")
    w = n = 0
    for o in opps:
        seen = os.path.exists(p) and any(l.startswith(f"{name}\t{o}\t") for l in open(p))
        if not seen:
            py(os.path.join(LAB, "held_run.py"), p, name, o, "maps_pool86:0:86")
        for l in open(p):
            q = l.split("\t")
            if q[0] == name and q[1] == o:
                w += float(q[4])
                n += 1
    return 100 * w / max(1, n), n


def panel():
    L = load("ladder.json", [])
    me = next((i for i, t in enumerate(L) if t["teamId"].startswith(US)), 60)
    pool = [t for t in L[max(0, me - CFG["panel_rank_above"]):me + CFG["panel_rank_below"]] if not t["teamId"].startswith(US)]
    rng = random.Random(time.strftime("%Y%m%d"))
    above = [t for t in pool if t["rank"] < L[me]["rank"]]
    below = [t for t in pool if t["rank"] > L[me]["rank"]]
    k = CFG["panel_size"]
    return rng.sample(above, min(len(above), k * 3 // 4)) + rng.sample(below, min(len(below), k - k * 3 // 4))


def wait_quota(n):
    """waits until the hour's team quota has room, keeping some for teammates"""
    while not stopped():
        q = (cli_json("match-groups", "quota") or {}).get("quota")
        if q and q["limit"] - q["used"] - CFG["quota_reserve"] >= n:
            return True
        log(f"waiting for quota: {q}")
        time.sleep(300)
    return False


def finished(gid):
    m = (cli_json("match-groups", "show", gid) or {}).get("matches", [])
    return m if len(m) >= 5 and all(x.get("status") in ("finished", "failed", "cancelled", "error") for x in m) else None


def collect(gids, limit=5400):
    t0 = time.time()
    out, left = {}, set(gids)
    while left and time.time() - t0 < limit and not stopped():
        for g in list(left):
            m = finished(g)
            if m:
                out[g] = sorted(m, key=lambda x: x["position"])
                left.discard(g)
        if left:
            time.sleep(30)
    return out


def ours(m):
    return [t for t in m["teams"] if t["teamId"].startswith(US)][0]


def baseline(champion):
    """The champion's games against the panel; reused for every candidate until the champion changes or it is three days old."""
    b = load("baseline.json", {})
    if b.get("version") == champion and time.time() - b.get("t", 0) < 3 * 86400 and len(b.get("groups", [])) >= 10:
        return b
    T = panel()
    n = CFG["ab_groups"]
    if not wait_quota(n):
        return None
    made = []
    for i in range(n):
        t = T[i % len(T)]
        sides = "a,b,a,b,a" if i % 2 == 0 else "b,a,b,a,b"
        r = cli("match-groups", "create", t["teamId"], "--sides", sides, "--json")
        try:
            d = json.loads(r.stdout)
            made.append(dict(group=d.get("groupId") or d.get("id"), team=t["teamId"], rank=t["rank"], rating=t["rating"]))
        except Exception:
            log(f"baseline: could not queue: {asc(r.stdout)[:120]} {asc(r.stderr)[:120]}")
        time.sleep(4)
    log(f"baseline of v{champion}: {len(made)} groups queued")
    res = collect([x["group"] for x in made])
    for x in made:
        ms = res.get(x["group"])
        if ms:
            x["maps"] = [m["map"] for m in ms]
            x["sides"] = [ours(m)["side"] for m in ms]
            x["results"] = [ours(m).get("result") for m in ms]
    made = [x for x in made if x.get("results")]
    w = sum(r == "win" for x in made for r in x["results"])
    g = sum(len(x["results"]) for x in made)
    b = dict(version=champion, t=time.time(), groups=made)
    save("baseline.json", b)
    log(f"baseline of v{champion}: {w}/{g} = {100 * w / max(1, g):.1f}%")
    return b


def team_busy(d):
    """Someone uploaded or switched the team's bot recently: don't swap it under them. (statusAt also moves when games finish, so it can't tell us this.)"""
    now = time.time()
    st = load("state.json", {})
    live = (d or {}).get("active", {}).get("version")
    if live != st.get("live_seen"):
        st["live_seen"], st["live_seen_t"] = live, now
        save("state.json", st)
    rows = (d or {}).get("submissions", (d or {}).get("versions", []))
    newest = max((x.get("createdAt", "") for x in rows), default="")
    try:
        t_new = time.mktime(time.strptime(newest[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except Exception:
        t_new = 0
    ours = set(st.get("our_versions", []))
    mine = any(x.get("createdAt", "") == newest and x["version"] in ours for x in rows)
    q = CFG["quiet_minutes"] * 60
    return (not mine and now - t_new < q) or (live not in ours and now - st.get("live_seen_t", 0) < q and st.get("live_expected") != live)


def submit(c):
    """Upload (it goes live once built) and return its version number."""
    before, _ = live_version()
    r = cli("submit", f"bots/{c['name']}", "--note", asc(c.get("label", c["name"]))[:78], tries=2)
    log(f"submit {c['name']}: {asc(r.stdout).strip()[-120:]}")
    m = re.search(r"version (\d+)", r.stdout)
    v = int(m.group(1)) if m else None
    if v is not None:
        st = load("state.json", {})
        st["our_versions"] = st.get("our_versions", []) + [v]
        save("state.json", st)
    t0 = time.time()
    while time.time() - t0 < 5400 and not stopped():
        live, d = live_version()
        if v is not None and live == v:
            log(f"v{v} is live")
            return v
        row = [x for x in (d or {}).get("submissions", (d or {}).get("versions", [])) if x["version"] == v]
        if row and row[0]["status"] in ("failed", "error", "rejected"):
            log(f"v{v} build {row[0]['status']}")
            return None
        time.sleep(30)
    return None


def activate(v):
    r = cli("submissions", "activate", str(v))
    log(f"activate v{v}: {asc(r.stdout + r.stderr).strip()[:100]}")
    t0 = time.time()
    while time.time() - t0 < 900:
        live, d = live_version()
        if live == v:
            st = load("state.json", {})
            st["live_expected"] = v
            save("state.json", st)
            return True
        time.sleep(15)
    return False


def platform_ab(c, champion, base):
    """Candidate replays the baseline; returns gain, se, n, version; the champion is live again at the end unless the caller promotes."""
    if not wait_quota(len(base["groups"])):
        return None
    v = submit(c)
    if v is None:
        activate(champion)
        return None
    made = []
    try:
        for x in base["groups"]:
            r = cli("match-groups", "create", x["team"], "--source-group", x["group"], "--maps", ",".join(x["maps"]), "--sides", ",".join(x["sides"]), "--json")
            try:
                d = json.loads(r.stdout)
                made.append(dict(new=d.get("groupId") or d.get("id"), results=x["results"], maps=x["maps"]))
            except Exception:
                log(f"ab: could not queue: {asc(r.stdout)[:120]} {asc(r.stderr)[:120]}")
            time.sleep(4)
        res = collect([m["new"] for m in made])
    finally:
        live, _ = live_version()
        if live not in (v, champion):
            log(f"live changed to v{live} during the test: someone else is using it; result not valid")
            return dict(version=v, invalid=True)
        activate(champion)
    a = b = ao = bo = n = 0
    for m in made:
        ms = res.get(m["new"])
        if not ms:
            continue
        for mm, base_r, map_ in zip(ms, m["results"], m["maps"]):
            cand = ours(mm).get("result")
            if mm["map"] != map_ or cand not in ("win", "loss") or base_r not in ("win", "loss"):
                continue
            n += 1
            a += cand == "win"
            b += base_r == "win"
            ao += cand == "win" and base_r == "loss"
            bo += cand == "loss" and base_r == "win"
    gain = 100 * (a - b) / max(1, n)
    se = 100 * math.sqrt(ao + bo) / max(1, n)
    log(f"ab {c['name']} v{v} vs v{champion}: {a}/{n} vs {b}/{n}, gain {gain:+.1f} +- {se:.1f}")
    return dict(version=v, gain=round(gain, 1), se=round(se, 1), n=n, cand=a, base=b)
