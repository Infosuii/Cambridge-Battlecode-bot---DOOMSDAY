from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from statistics import mean
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'v111-capture-owner-probe'))
from compare import opponents, play, plan, project, sha, stock, summarize

out=project.parents[1]/'outputs/rl-execution'
inputs=[out/'V111_CAPTURE_OWNER_PROBE.json',out/'V111_CAPTURE_OWNER_EXTENSION.json']
maps={}
controls=[]
for p in inputs:
    d=json.loads(p.read_text())
    setup=d.get('plan',d.get('artifacts'))
    assert setup['stock']==sha(stock) and setup['opponents']=={k:sha(v) for k,v in opponents.items()}
    maps.update((m['file'],m) for m in setup['maps'])
    controls.extend(d['matches'])
assert len(controls)==len({(x['map'],x['opponent'],x['side']) for x in controls})==56
assert len({r['map'] for r in controls})==7
candidate=here/'bots/route/.cambc/build-release/bot-injected.wasm'
setup=dict(stock=sha(stock),candidate=sha(candidate),opponents=plan['opponents'],fuel=plan['fuel'],
           engine=plan['engine'],map_names=sorted({r['map'] for r in controls}),
           controls={p.name:sha(p) for p in inputs})
(here/'plan.json').write_text(json.dumps(setup,indent=2)+'\n')

def evaluate(row):
    map_info,opp,side=maps[row['map']],row['opponent'],row['side']
    variant=play((map_info,opp,side),candidate)
    assert variant['seed']==row['stock']['seed']
    return dict(map=row['map'],family=map_info['family'],opponent=opp,side=side,stock=row['stock'],variant=variant)

results=[]
with (here/'games.jsonl').open('x') as stream, ThreadPoolExecutor(max_workers=2) as pool:
    for i,r in enumerate(pool.map(evaluate,controls),1):
        results.append(r)
        stream.write(json.dumps(r)+'\n')
        stream.flush()
        if i%8==0: print(f'{i}/{len(controls)} paired cells',flush=True)
family=defaultdict(list)
for r in results:
    family[r['family']].append(r['variant']['score']-r['stock']['score'])
summary=summarize(results)
report=dict(scope='Frozen paired development test with seven map families and four opponents. Stock controls reused with seed verification.',
            change='Separate respawn wait in elapsed rounds from weighted opportunity cost. Apply the same wait penalty to follow-up scoring.',
            limitations='Previously exposed development maps. This combined ablation cannot separate the elapsed-clock correction from applying the follow-up wait penalty.',
            plan=setup,summary=summary,family_effect={k:mean(v) for k,v in family.items()},matches=results)
(out/'V111_ROUTE_CLOCK_PROBE.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'summary':summary,'family_effect':report['family_effect']}))
