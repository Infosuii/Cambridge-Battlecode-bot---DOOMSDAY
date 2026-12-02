from pathlib import Path
import json,numpy as np
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'runs/head-update01-vs-native'
plan=json.loads((out/'plan.json').read_text());runs=json.loads((out/'runs.json').read_text());rows=[]
for r in runs['games']:
 assert r['returncode']==0
 s=json.loads(Path(r['stats']).read_text());team='team'+r['side'];enemy='teamB' if team=='teamA' else 'teamA'
 assert s['match']['mapHash']==r['map_sha256'] and s['diagnostics']['detailedCaptureComplete']
 scores={t['team']:int(t['submittedGems']) for t in s['teams']}
 score=.5 if s['match']['outcome']=='draw' else float(s['match']['outcome']==team)
 def fuel(t):return sum(len(e['entries']) for e in s['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==t)
 rows.append(dict(map=r['map'],family=r['family'],side=r['side'],score=score,ours=scores[team],theirs=scores[enemy],own_fuel_outs=fuel(team),opponent_fuel_outs=fuel(enemy),own_faults=s['diagnostics']['botFaults'][team],opponent_faults=s['diagnostics']['botFaults'][enemy]))
fam={}
for r in rows:fam.setdefault(r['family'],[]).append(r['score'])
values=list(fam.values());rng=np.random.default_rng(1104);boot=[np.mean([v for i in rng.integers(0,len(values),len(values)) for v in values[i]]) for _ in range(4000)]
report=dict(scope='Direct local development challenge of first learned head against frozen native neural baseline; NOT evolving-best Agent2 or ladder confirmation',status='COMPLETE',plan=plan,games=rows,win_score=sum(r['score'] for r in rows),cells=len(rows),families=len(values),family_cluster_bootstrap95=np.quantile(boot,[.025,.975]).tolist(),own_fuel_outs=sum(r['own_fuel_outs'] for r in rows),opponent_fuel_outs=sum(r['opponent_fuel_outs'] for r in rows),faults=sum(r['own_faults']+r['opponent_faults'] for r in rows),wall_seconds=runs['wall_seconds'],notes=['A second opponent family beyond v92; all15development maps/both sides; no training on these outcomes','This is the OLD one-shot head runtime, not R1 latest cache fix; do not attribute results to new implementation','Freshest Agent2 branch source remains afb43b88 within6c2244e2; baseline configuration is pinned, not certified latest best bot','Confirmation remains reserved and unrun'])
Path('outputs/rl-execution/HEAD_VS_NATIVE_CHALLENGE.json').write_text(json.dumps(report,indent=2)+'\n');(Path(__file__).parent/'vs_native_report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('games','plan')},indent=2))
