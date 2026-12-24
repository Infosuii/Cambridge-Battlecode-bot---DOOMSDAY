"""Summary reducer adapted from supplied auto.zip; no platform side effects."""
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

