from pathlib import Path
import json,sys
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'runs/head-update01-dev'
sys.path.insert(0,str(ROOT/'r1_head_tools'));import head_rows as HR;import head_export as HX
plan=json.loads((out/'plan.json').read_text());runs=json.loads((out/'runs.json').read_text());rows=[];headrows=[]
for r in runs['games']:
 assert r['returncode']==0
 s=json.loads(Path(r['stats']).read_text());team='team'+r['side'];scores={t['team']:int(t['submittedGems']) for t in s['teams']}
 assert s['match']['mapHash']==r['map_sha256'] and s['diagnostics']['detailedCaptureComplete']
 assert s['match']['outcome'] in ('teamA','teamB','draw')
 score=.5 if s['match']['outcome']=='draw' else float(s['match']['outcome']==team)
 fuel=sum(len(e['entries']) for e in s['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==team)
 markers=Counter()
 raw=(Path(r['raw'])/('team-'+r['side'].lower()+'.stdout')).read_bytes()
 for line in raw.replace(b'\x00',b'\n').decode().splitlines():
  q=line.split()
  if not q:continue
  markers[q[0]]+=1
  if r['candidate']=='head1' and q[0]=='CNR2':headrows.append(HR.parse_cnr2(q))
 rows.append(dict(candidate=r['candidate'],map=r['map'],family=r['family'],side=r['side'],score=score,ours=scores[team],theirs=scores['teamB' if team=='teamA' else 'teamA'],rounds=s['match']['roundsStarted'],fuel_outs=fuel,faults=s['diagnostics']['botFaults'][team],head_decisions=markers['CNR2'],head_skips=markers['CNS2']))
summary={name:dict(games=sum(r['candidate']==name for r in rows),win_score=sum(r['score'] for r in rows if r['candidate']==name),fuel_outs=sum(r['fuel_outs'] for r in rows if r['candidate']==name),faults=sum(r['faults'] for r in rows if r['candidate']==name),head_decisions=sum(r['head_decisions'] for r in rows if r['candidate']==name),head_skips=sum(r['head_skips'] for r in rows if r['candidate']==name)) for name in plan['candidate_hashes']}
def paired(a,b):
 ar={(r['map'],r['side']):r for r in rows if r['candidate']==a};br={(r['map'],r['side']):r for r in rows if r['candidate']==b}
 assert len(ar)==len(br)==30 and set(ar)==set(br)
 grouped={}
 for k,r in ar.items():grouped.setdefault(r['family'],[]).append(r['score']-br[k]['score'])
 fam=list(grouped.values());rng=np.random.default_rng(1104);samples=[]
 for _ in range(4000):samples.append(np.mean([d for i in rng.integers(0,len(fam),len(fam)) for d in fam[i]]))
 return dict(paired_delta=float(np.mean([d for ds in fam for d in ds])),family_cluster_bootstrap95=np.quantile(samples,[.025,.975]).tolist(),families=len(fam),cells=30,identical_score_cells=sum(ar[k]['score']==br[k]['score'] for k in ar))
m,ver=HX.load_header(str(ROOT/'head-integration-review/bots/submission/src/clna_head_w.h'))
a,p=HR.replay(m,headrows);maxlog=float(np.max(np.abs(np.log(p)-np.log([r['p'] for r in headrows]))));assert maxlog<2e-4
report=dict(scope='First real learned-head matched development evaluation; not confirmation or ladder proof',status='COMPLETE',plan=plan,summary=summary,comparisons={a+' - '+b:paired(a,b) for a,b in [('head1','head0'),('native','head0'),('head1','native')]},head1_export_replay=dict(rows=len(headrows),version=ver,max_logp_error=maxlog),wall_seconds=runs['wall_seconds'],games=rows,notes=['Training opponent was raw v92 WASM45508c3f; this evaluation uses canonical SDK release v92 b260ebe4. Both explicitly pinned.','Head0/head1 are same source/guard and initial vs learned weights; native is frozen pretrained canonical SDK release artifact.','One tiny update and13development families, one opponent family; no broad strength or future-superiority inference.'])
(Path(__file__).parent/'eval_report.json').write_text(json.dumps(report,indent=2)+'\n');Path('outputs/rl-execution/FIRST_REAL_HEAD_EVALUATION.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('games','plan')},indent=2))
