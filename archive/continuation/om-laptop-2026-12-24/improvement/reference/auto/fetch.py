"""Step 1: get games. New ranked and unranked games of our team, and a sample of the top teams' games, reduced at once to compact rows (data/games.jsonl), so the raw statistics (about 1 MB a game) never pile up. Other teams' champion names are hidden by the platform, draft picks are not.
usage: python -P agent2/auto/fetch.py [--own N] [--top N]"""
import json, os, sys, tempfile, time
sys_path_fix = __import__("sys").path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from core import *

RR = (50, 100, 200, 300, 400, 600, 800)
MET = ("earnedGold", "collectedGems", "submittedGems", "gems", "kills", "deaths", "monsterDamageDone", "championDamageDone")


def compact(res, team):
    ros = [c for c in res["roster"]["champions"] if c["team"] == team]
    ids = {c["id"]: c["name"] for c in ros}
    tl = {}
    for t in res["championTimelines"]:
        if t["owner"].get("id") in ids and t["metric"] in MET:
            v = []
            for run in t["runs"]:
                v.extend([float(run["value"])] * int(run["duration"]))
            tl[(t["owner"]["id"], t["metric"])] = v

    def at(i, m, r):
        v = tl.get((i, m))
        return (v[min(r, len(v) - 1)] if r is not None else v[-1]) if v else 0.0

    out = {m[:6]: [round(sum(at(i, m, r) for i in ids), 1) for r in RR] + [round(sum(at(i, m, None) for i in ids), 1)] for m in MET}
    ev = {"lost": 0.0, "camp": 0, "death_rounds": [], "fam": {}}
    for e in res["events"]:
        oid = e["owner"].get("id")
        if oid not in ids:
            continue
        if e["kind"] == "death":
            g = tl.get((oid, "gems"), [0.0])
            for x in e["entries"]:
                r = x["timestamp"]["round"]
                ev["lost"] += max(g[max(0, min(r - j, len(g) - 1))] for j in (0, 1, 2))
                ev["camp"] += str(x.get("context")) == "camp"
                ev["death_rounds"].append(r)
        elif e["kind"] == "buyItem":
            for x in e["entries"]:
                f = x["target"]["name"].split(" ")[0]
                ev["fam"][f] = ev["fam"].get(f, 0) + 1
    gold = sorted((at(i, "earnedGold", None) for i in ids), reverse=True)
    bank = sorted((at(i, "submittedGems", None) for i in ids), reverse=True)
    out.update(lost=round(ev["lost"]), camp=ev["camp"], deaths_at=sorted(ev["death_rounds"])[:12], fam=ev["fam"], gold_top=round(gold[0] / max(1.0, sum(gold)), 3) if gold else 0, bank_top=round(bank[0] / max(1.0, sum(bank)), 3) if bank else 0,
               names=sorted(ids.values()))
    return out


def summary(mid):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "s.json")
        for k in range(3):
            cli("matches", "summary", mid, "--json", "-o", p)
            if os.path.exists(p):
                break
            time.sleep(10 * (k + 1))
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None


def rows_of(team, kind, limit, seen):
    d = cli_json("matches", "list", "--team", team, "--kind", kind, "--limit", str(limit))
    return [m for m in (d or {}).get("matches", []) if m.get("status") == "finished" and m["matchId"] not in seen]


def run(own=None, top=None):
    own = CFG["fetch_own_per_run"] if own is None else own
    top = CFG["fetch_top_per_team"] if top is None else top
    seen = {r["id"] for r in read_jsonl("games.jsonl")}
    L = ladder()
    if L:
        save("ladder.json", L)
    else:
        L = load("ladder.json", [])
    T = {t["teamId"]: t for t in L}
    versions = load("versions.json", {})  # activation log: filled by the loop
    added = 0
    me = next((t for t in L if t["teamId"].startswith(US)), None)
    if me:
        append_jsonl("rating.jsonl", [dict(at=time.strftime("%Y-%m-%dT%H:%M:%S"), rank=me["rank"], rating=me["rating"], matches=me["matches"])])
    jobs = []
    for kind in ("ranked", "unranked"):
        for m in rows_of("me", kind, 100, seen)[:own]:
            jobs.append((m, True))
    for t in L[:CFG["fetch_top_teams"]]:
        if t["teamId"].startswith(US):
            continue
        for m in rows_of(t["teamId"], "ranked", 40, seen)[:top]:
            jobs.append((m, False))
    done = set()
    for m, is_own in jobs:
        if stopped() or m["matchId"] in done:
            continue
        done.add(m["matchId"])
        res = summary(m["matchId"])
        if not res:
            continue
        row = dict(id=m["matchId"], group=m.get("groupId"), at=m["createdAt"], kind=m["kind"], map=m["map"], end=m.get("endReason"), rounds=res["match"].get("roundsCompleted"), own=is_own, teams=[])
        for x in m["teams"]:
            tm = "teamA" if x["side"] == "a" else "teamB"
            lad = T.get(x["teamId"], {})
            row["teams"].append(dict(id=x["teamId"], us=x["teamId"].startswith(US), side=x["side"], result=x.get("result"), picks=x.get("draftPicks"), rank=lad.get("rank"), rating=lad.get("rating"), s=compact(res, tm)))
        append_jsonl("games.jsonl", [row])
        added += 1
    log(f"fetch: {added} new games ({sum(1 for _, o in jobs if o)} ours queued), total {len(seen) + added}")
    return added


if __name__ == "__main__":
    a = sys.argv[1:]
    run(int(a[a.index("--own") + 1]) if "--own" in a else None, int(a[a.index("--top") + 1]) if "--top" in a else None)
