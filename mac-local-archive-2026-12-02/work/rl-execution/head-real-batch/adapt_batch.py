"""Audit actual CNR2/CNX3 release logs and adapt to JOHNDOE's strict learner bundle."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,sys
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'r1_head_tools'));import head_rows as HR;import head_export as HX
sys.path.insert(0,str(ROOT/'target_head_reference'));from train_head import weight_hash,ABI
rawroot=ROOT/'runs/head-initial-mac16';out=Path(__file__).parent/'bundle';out.mkdir(exist_ok=False)
plan=json.loads((rawroot/'plan.json').read_text());runs=json.loads((rawroot/'run_results.json').read_text())
model,version=HX.load_header(str(ROOT/'head-integration-review/bots/submission/src/clna_head_w.h'))
allrows=[];allgame=[];episodes=[];report=[]
for i,run in enumerate(runs['games']):
    m=next(x for x in plan['maps'] if x['file']==run['map']);s=json.loads(Path(run['stats']).read_text());team='team'+run['side']
    assert s['match']['mapHash']==m['sha256']
    assert s['diagnostics']['detailedCaptureComplete'] and not s['diagnostics']['botFaults'][team]
    assert s['match']['outcome'] in ('teamA','teamB','draw')
    raw=(Path(run['raw'])/('team-'+run['side'].lower()+'.stdout')).read_bytes();assert len(raw)<67108864
    rows=[];execution={};skips=Counter()
    for line in raw.replace(b'\x00',b'\n').decode('utf-8',errors='strict').splitlines():
        q=line.split()
        if not q:continue
        if q[0]=='CNR2':
            r=HR.parse_cnr2(q)
            assert len(set(r['groups']))==len(r['groups']) and np.isfinite(r['native']).all()
            assert 0<=r['alpha']<=1 and 0<r['p']<=1 and r['pub']<=r['round']
            rows.append(r)
        elif q[0]=='CNX3':
            assert len(q)==6
            key=(int(q[3]),int(q[4]));assert key not in execution
            execution[key]=int(q[5])
        elif q[0]=='CNS2':assert len(q)==5;skips[int(q[4])]+=1
        else:raise ValueError('unexpected stdout row '+line[:80])
    keys=[(r['body'],r['index']) for r in rows];assert len(set(keys))==len(keys) and set(keys)==set(execution)
    for body in set(r['body'] for r in rows):
        ix=sorted(r['index'] for r in rows if r['body']==body);assert ix==list(range(1,len(ix)+1))
    if rows:
        alpha,p=HR.replay(model,rows);logerr=float(np.max(np.abs(np.log(p)-np.log([r['p'] for r in rows]))))
        assert logerr<=2e-4
    else:logerr=0.
    outcome=0 if s['match']['outcome']=='draw' else (1 if s['match']['outcome']==team else -1)
    ep=dict(key='|'.join([m['sha256'],run['side'],plan['candidate_wasm_sha256'],plan['opponent_wasm_sha256'],s['match']['seed']]),
            map_sha256=m['sha256'],status='terminated',truncated=False,all_decisions_present=True,terminal_outcome=outcome,decisions=len(rows))
    episodes.append(ep);allrows.extend(rows);allgame.extend([i]*len(rows))
    scores={t['team']:int(t['submittedGems']) for t in s['teams']}
    fuel=sum(len(e['entries']) for e in s['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==team)
    report.append(dict(map=m['file'],family=m['family'],side=run['side'],outcome=outcome,ours=scores[team],theirs=scores['teamB' if team=='teamA' else 'teamA'],decisions=len(rows),execution_rows=len(execution),skips=dict(skips),reassigned=sum(execution[k]!=r['chosen'] for k,r in zip(keys,rows)),replay_max_logp_error=logerr,fuel_outs=fuel,faults=0,raw_bytes=len(raw)))
b=HR.batch(allrows)
np.savez(out/'data.npz',context=b['ctx'],camps=b['camp'],features=b['feat'],native_logits=b['nat'],valid=b['valid'],mapping=b['map'],reference=b['ref'],action=b['act'],old_logp=np.log([r['p'] for r in allrows]).astype(np.float32),game=np.array(allgame,dtype=np.int64),body_id=np.array([r['body'] for r in allrows],dtype=np.int64),decision_index=np.array([r['index'] for r in allrows],dtype=np.int64))
source=ROOT/'head-integration-review/bots/submission/src'
tree=hashlib.sha256(''.join(p.name+':'+hashlib.sha256(p.read_bytes()).hexdigest()+'\n' for p in sorted(source.iterdir()) if p.is_file()).encode()).hexdigest()
meta=dict(schema='jd-head-training-adapter-v1',architecture=ABI,data_origin='engine',feature_abi_sha256=HX.HEAD_ABI_HASH,policy_weights_sha256=weight_hash(model),executor_sha256=tree,collector_source_sha256=tree,wasm_sha256=plan['candidate_wasm_sha256'],engine_sha256=s['match']['engineBuildHash'],data_sha256=hashlib.sha256((out/'data.npz').read_bytes()).hexdigest(),camp_count=10,physical_count=14,episodes=episodes,source_ref=plan['source_ref'],source_tree_kind='sorted immediate src filenames and SHA256, own macro overlay',host=plan['host'],policy_version=version)
(out/'manifest.json').write_text(json.dumps(meta,indent=2))
rep=dict(scope='REAL release initial-head collection, not learned strength',source_ref=plan['source_ref'],candidate_wasm_sha256=plan['candidate_wasm_sha256'],opponent_wasm_sha256=plan['opponent_wasm_sha256'],feature_abi=HX.HEAD_ABI_HASH,policy_weights_sha256=weight_hash(model),games=report,decisions=len(allrows),wins=sum(x['outcome']==1 for x in report),losses=sum(x['outcome']==-1 for x in report),families=len(set(x['family'] for x in report)),max_logp_error=max(x['replay_max_logp_error'] for x in report),collection_wall_seconds=runs['wall_seconds'])
(Path(__file__).parent/'collection_report.json').write_text(json.dumps(rep,indent=2)+'\n');print(json.dumps({k:v for k,v in rep.items() if k!='games'},indent=2))
