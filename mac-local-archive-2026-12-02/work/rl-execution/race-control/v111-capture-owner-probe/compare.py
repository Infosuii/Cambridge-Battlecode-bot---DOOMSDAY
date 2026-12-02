from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
race = here.parent
sys.path.insert(0, str(race / "v111-recall-screen"))
from screen import opponents, engine_hash, runtime, project, stock

screen = race / "v111-recall-screen"
plan = json.loads((screen / "plan.json").read_text())
maps = plan["maps"][:2]
candidate = here / "bots/owner/.cambc/build-release/bot-injected.wasm"
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def measure(stats, side, horizon):
    own = "team"+side
    other = "team"+("B" if side=="A" else "A")
    out = {t:dict(clears=0,camp_gems=0,payouts=0,split_payouts=0) for t in (own,other)}
    payout = defaultdict(set)
    for e in stats["events"]:
        kind, team = e["kind"],e["owner"].get("team")
        if team not in out or kind not in ("campClear","gemCollection"):
            continue
        for a in e["entries"]:
            stamp, target = a["timestamp"],a["target"]
            if stamp["round"] > horizon or not isinstance(target,dict) or target["kind"]!="campGroup":
                continue
            if kind=="campClear":
                out[team]["clears"]+=1
            elif int(a["value"])>0:
                out[team]["camp_gems"]+=int(a["value"])
                payout[team,target["id"],stamp["input"]].add(e["owner"]["id"])
    for (team,_,_),actors in payout.items():
        out[team]["payouts"]+=1
        out[team]["split_payouts"]+=len(actors)>1
    return {"own":out[own],"opponent":out[other]}

def read(stats, m, side):
    match=stats["match"]
    assert match["mapHash"]==m["sha256"] and match["engineBuildHash"]==engine_hash
    assert stats["diagnostics"]["detailedCaptureComplete"] and not any(stats["diagnostics"]["botFaults"].values())
    own="team"+side
    return dict(seed=match["seed"],score=.5 if match["outcome"]=="draw" else int(match["outcome"]==own),
                rounds=match["roundsCompleted"],
                phases={str(n):measure(stats,side,n) for n in (500,2000) if n==2000 or match["roundsCompleted"]>n})

def play(cell, artifact=candidate):
    m,opp,side=cell
    labels=[["--label","candidate","--language","cpp",str(artifact)],
            ["--label",opp,"--language","cpp",str(opponents[opp])]]
    if side=="B":
        labels.reverse()
    with TemporaryDirectory(dir=here) as td:
        dst=Path(td)
        subprocess.run([str(project/"runtime-v5/cambc"),"__run-match","--rounds","2000",
                        "--map",str(runtime/"maps"/m["file"]),"--outdir",str(dst/"game"),
                        "--statistics",str(dst/"stats.json"),"--json","--fuel-quantum","100000",
                        "--log-limit","0",*labels[0],"--",*labels[1]],cwd=runtime,check=True,
                       capture_output=True,timeout=180)
        stats=json.loads((dst/"stats.json").read_text())
    return read(stats,m,side)

def cells():
    return [(m,o,s) for m in maps for o in opponents for s in ("A","B")]

def summarize(rows):
    return {opp:{"stock":sum(r["stock"]["score"] for r in rs),"variant":sum(r["variant"]["score"] for r in rs),
        "games":len(rs),"round500_median_change_in_camp_gem_differential":median(
            (r["variant"]["phases"]["500"]["own"]["camp_gems"]-r["variant"]["phases"]["500"]["opponent"]["camp_gems"])
           -(r["stock"]["phases"]["500"]["own"]["camp_gems"]-r["stock"]["phases"]["500"]["opponent"]["camp_gems"])
            for r in rs if "500" in r["stock"]["phases"] and "500" in r["variant"]["phases"]),
        "stock_split_payouts":sum(r["stock"]["phases"]["2000"]["own"]["split_payouts"] for r in rs),
        "variant_split_payouts":sum(r["variant"]["phases"]["2000"]["own"]["split_payouts"] for r in rs)}
        for opp in opponents for rs in [[r for r in rows if r["opponent"]==opp]]}

if __name__=="__main__":
    arm_path=here/"variant.json"
    if not arm_path.exists():
        assert sha(stock)==plan["stock"] and all(sha(path)==plan["opponents"][name] for name,path in opponents.items())
        with ThreadPoolExecutor(max_workers=2) as pool:
            variant=list(pool.map(play,cells()))
        arm_path.write_text(json.dumps({"sha256":sha(candidate),"rows":variant},indent=2)+"\n")
    payload=json.loads(arm_path.read_text())
    assert payload["sha256"]==sha(candidate)
    rows=[]
    for (m,o,s),variant in zip(cells(),payload["rows"],strict=True):
        p=screen/f"{Path(m['file']).stem}-{o}-{s}.json"
        if not p.exists():
            continue
        a=read(json.loads(p.read_text()),m,s)
        assert a["seed"]==variant["seed"]
        rows.append(dict(map=m["file"],opponent=o,side=s,stock=a,variant=variant))
    if len(rows)!=len(cells()):
        print(f"Variant arm completed. {len(rows)}/{len(cells())} stock statistics available.")
        raise SystemExit(0)
    summary=summarize(rows)
    data=dict(scope="Exploratory paired test on the first two development families in the stock replay screen. Both sides against four opponents at 100k.",change="Enable existing A3_ONE_OWNER on stock v111.",artifacts=plan|{"candidate":sha(candidate)},summary=summary,matches=rows)
    out=project.parents[1]/"outputs/rl-execution/V111_CAPTURE_OWNER_PROBE.json"
    out.write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps(summary))
