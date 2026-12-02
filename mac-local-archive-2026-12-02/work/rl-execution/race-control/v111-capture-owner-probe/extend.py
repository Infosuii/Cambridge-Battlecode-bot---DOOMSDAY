from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import mean

from compare import candidate, engine_hash, here, opponents, plan, play, project, race, sha, stock, summarize

source = json.loads((race / "v111-cpg-diagnosis/plan.json").read_text())
excluded = {m["family"] for m in plan["maps"]}
unseen_to_probe = {}
for map_info in source["maps"]:
    if map_info["family"] not in excluded:
        unseen_to_probe.setdefault(map_info["family"],map_info)
maps = list(unseen_to_probe.values())[::2]
cells = [(m,o,s) for m in maps for o in opponents for s in ("A","B")]
assert len(maps)==5 and len(cells)==40
assert sha(stock)==plan["stock"] and all(sha(path)==plan["opponents"][o] for o,path in opponents.items())
probe = json.loads((project.parents[1]/"outputs/rl-execution/V111_CAPTURE_OWNER_PROBE.json").read_text())
assert sha(candidate)==probe["artifacts"]["candidate"]
setup = dict(maps=maps, opponents=plan["opponents"], engine=engine_hash, fuel=100000,
             stock=sha(stock), candidate=sha(candidate), families_excluded=sorted(excluded))
(here/"extension-plan.json").write_text(json.dumps(setup,indent=2)+"\n")
def paired(cell):
    m,o,s=cell
    a,b=play(cell,stock),play(cell,candidate)
    assert a["seed"]==b["seed"]
    return dict(map=m["file"],family=m["family"],opponent=o,side=s,stock=a,variant=b)
rows=[]
with (here/"extension-games.jsonl").open("x") as stream, ThreadPoolExecutor(max_workers=2) as pool:
    for i,row in enumerate(pool.map(paired,cells),1):
        rows.append(row)
        stream.write(json.dumps(row)+"\n")
        stream.flush()
        if i%8==0: print(f"{i}/{len(cells)} paired cells",flush=True)
delta=defaultdict(list)
for r in rows:
    delta[r["family"]].append(r["variant"]["score"]-r["stock"]["score"])
result=dict(scope="Paired follow-up on five additional development map families, selected by taking every second distinct family outside the stock recall screen. Same candidate binary as the original probe.",
            limits="Development evidence. These maps were withheld from the original probe, but remain part of the exposed development panel.",
            plan=setup,summary=summarize(rows),family_effect={k:mean(v) for k,v in delta.items()},matches=rows)
out=project.parents[1]/"outputs/rl-execution/V111_CAPTURE_OWNER_EXTENSION.json"
out.write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps({"summary":result["summary"],"family_effect":result["family_effect"]}))
