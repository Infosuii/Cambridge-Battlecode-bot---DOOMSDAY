from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
race = here.parent
root = race.parent
runtime = root / "current-runtime-project"
report_dir = root.parents[1] / "outputs/rl-execution"
diagnosis = json.loads((report_dir / "V111_CPG_BANKING_DIAGNOSIS.json").read_text())
plan = json.loads((race / "v111-cpg-diagnosis/plan.json").read_text())
stock = race / "stock-v111-import/bots/submission/.cambc/build-release/bot-injected.wasm"
cpg = race / "cpg-reference/cpg.wasm"
for name, artifact in (("candidate",stock),("cpg",cpg)):
    assert hashlib.sha256(artifact.read_bytes()).hexdigest() == plan["artifacts"][name]

def attribute(stats, horizon):
    metrics = {t: dict(clears=0,camp_gems=0,credited_to_clearing_team=0,stolen_gems=0,
                       lost_to_other_team=0,unlinked_gems=0) for t in ("teamA","teamB")}
    records = []
    for event in stats["events"]:
        if event["kind"] not in ("campClear", "gemCollection"):
            continue
        team = event["owner"].get("team")
        if team not in metrics:
            continue
        for item in event["entries"]:
            target = item["target"]
            if isinstance(target,dict) and target["kind"] == "campGroup" and item["timestamp"]["round"] <= horizon:
                records.append((item["timestamp"]["ordinal"], target["id"], team,
                                event["kind"], int(item["value"])))
    last = {}
    for _, group, team, kind, gems in sorted(records):
        m = metrics[team]
        if kind == "campClear":
            m["clears"] += 1
            last[group] = team
        elif gems > 0:
            m["camp_gems"] += gems
            cleared = last.pop(group,None)
            if cleared is None:
                m["unlinked_gems"] += gems
            else:
                metrics[cleared]["credited_to_clearing_team"] += gems
                if cleared != team:
                    m["stolen_gems"] += gems
                    metrics[cleared]["lost_to_other_team"] += gems
    for m in metrics.values():
        assert m["camp_gems"] == m["credited_to_clearing_team"] + m["stolen_gems"] - m["lost_to_other_team"] + m["unlinked_gems"]
    return metrics

def run(previous):
    side = previous["side"]
    own, opp = ("teamA","teamB") if side == "A" else ("teamB","teamA")
    specs = [["--label","candidate","--language","cpp",str(stock)],
             ["--label","cpg","--language","cpp",str(cpg)]]
    if side == "B":
        specs.reverse()
    with TemporaryDirectory(dir=here) as tmp:
        path = Path(tmp)
        subprocess.run([str(root/"runtime-v5/cambc"),"__run-match","--rounds","2000",
                        "--map",str(runtime/"maps"/previous["map"]),"--outdir",str(path/"game"),
                        "--statistics",str(path/"stats.json"),"--json","--fuel-quantum","100000",
                        "--log-limit","0",*specs[0],"--",*specs[1]],cwd=runtime,check=True,
                       capture_output=True,timeout=180)
        stats = json.loads((path/"stats.json").read_text())
    match = stats["match"]
    assert stats["diagnostics"]["detailedCaptureComplete"] and not any(stats["diagnostics"]["botFaults"].values())
    assert match["engineBuildHash"] == plan["engine_sha256"] and match["mapHash"] == previous["map_sha256"]
    assert match["seed"] == previous["seed"] and match["roundsStarted"] == previous["rounds"]
    assert int(match["outcome"] == own) == previous["score"]
    teams = {r["team"]:int(r["submittedGems"]) for r in stats["teams"]}
    assert teams[own] == previous["v111"].get("banked",0) and teams[opp] == previous["cpg"].get("banked",0)
    horizons = {}
    for key, horizon in (("500",500),("final",match["roundsStarted"])):
        if key == "500" and match["roundsCompleted"] <= horizon:
            continue
        m = attribute(stats,horizon)
        if key == "500":
            assert all(m[t]["camp_gems"] == previous["economy"][key][t]["camp_gems"] for t in (own,opp))
        horizons[key] = {"v111":m[own],"cpg":m[opp]}
    return {k:previous[k] for k in ("map","family","side","seed","score")} | {"horizons":horizons}

def summarize(rows):
    out = {}
    for key in ("500","final"):
        cells = [r["horizons"][key] for r in rows if key in r["horizons"]]
        differences = [{k:c["v111"][k]-c["cpg"][k] for k in c["v111"]} for c in cells]
        out[key] = {"games":len(cells),"median_v111_minus_cpg":{k:median(d[k] for d in differences) for k in differences[0]},
                    "v111_deficit_games":{k:sum(d[k]<0 for d in differences) for k in differences[0]},
                    "v111":{k:sum(c["v111"][k] for c in cells) for k in cells[0]["v111"]},
                    "cpg":{k:sum(c["cpg"][k] for c in cells) for k in cells[0]["cpg"]}}
    return out

with ThreadPoolExecutor(max_workers=2) as pool:
    rows = list(pool.map(run,diagnosis["matches"]))
assert len(rows)==30
summary = {label:summarize([r for r in rows if r["score"]==score]) for label,score in (("losses",0),("wins",1))}
report = {"scope":"Matched deterministic reproduction of the stock v111 versus CPG development panel, 15 maps both sides, Engine 3 at 100k.",
          "rule":"Assign each positive camp collection to the most recent preceding clear of the same group, at most once per clear. Unmatched captures stay separate. The credited value uses eventual collected gems by the stated horizon.",
          "limits":"Win/loss conditioning is descriptive. The data do not show whether modifying camp selection would change wins. The sole opponent is CPG.",
          "summary":summary,"matches":rows}
(report_dir/"V111_CPG_CAMP_ATTRIBUTION.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(summary))
