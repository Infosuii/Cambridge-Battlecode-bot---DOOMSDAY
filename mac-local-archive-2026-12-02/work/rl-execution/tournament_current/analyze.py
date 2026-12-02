"""Matched current-engine development report; no checkpoint selection."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
r=Path(__file__).resolve().parents[1];sys.path.insert(0,str(r/'native_pointer_reference'))
from gem_accounting import audit
p=r/'runs/tournament-engine3-dev01';plan=json.loads((p/'plan.json').read_text());runs=json.loads((p/'runs.json').read_text());assert len(runs['games'])==360
cells=[]
for row in runs['games']:
 assert row['returncode']==0
 d=json.loads(Path(row['stats']).read_text());audit(d)
 assert d['match']['engineBuildHash']=='96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'
 assert d['match']['mapHash']==row['map_sha256'] and d['diagnostics']['detailedCaptureComplete'] and not any(d['diagnostics']['botFaults'].values())
 team='team'+row['side'];enemy='teamB' if team=='teamA' else 'teamA';outcome=d['match']['outcome'];camp={team:0,enemy:0}
 for e in d['events']:
  if e['kind']=='gemCollection':camp[e['owner']['team']]+=sum(int(x['value']) for x in e['entries'] if x.get('context')=='campGroup')
 scores={x['team']:int(x['submittedGems']) for x in d['teams']}
 cells.append(dict(arm=row['candidate'],opponent=row['opponent'],map=row['map'],family=row['family'],side=row['side'],seed=d['match']['seed'],score=.5 if outcome=='draw' else float(outcome==team),own_fuel=sum(len(e['entries']) for e in d['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==team),rounds=d['match']['roundsStarted'],camp_margin=camp[team]-camp[enemy],submitted_margin=scores[team]-scores[enemy]))
rng=np.random.default_rng(110511);pairs={};comparisons={}
def summarize(rows):
 return dict(games=len(rows),wins=sum(x['score']==1 for x in rows),draws=sum(x['score']==.5 for x in rows),losses=sum(x['score']==0 for x in rows),own_fuel_outs=sum(x['own_fuel'] for x in rows),fuel_per1000_team_rounds=1000*sum(x['own_fuel'] for x in rows)/sum(x['rounds'] for x in rows),mean_camp_margin=float(np.mean([x['camp_margin'] for x in rows])),mean_submitted_margin=float(np.mean([x['submitted_margin'] for x in rows])))
def compare(opps):
 arms={a:{(c['opponent'],c['map'],c['side']):c for c in cells if c['arm']==a and c['opponent'] in opps} for a in ['initial','trained']};assert arms['initial'].keys()==arms['trained'].keys()
 assert all(arms['initial'][k]['seed']==arms['trained'][k]['seed'] for k in arms['initial'])
 fams=sorted({x['family'] for x in arms['initial'].values()});report={}
 for metric in ['score','camp_margin','submitted_margin','own_fuel']:
  groups=[np.array([x[metric]-arms['initial'][k][metric] for k,x in arms['trained'].items() if x['family']==f]) for f in fams]
  # Resample map families, preserving both sides and all opponents within family.
  bootstrap=[float(np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))]).mean()) for _ in range(10000)]
  report[metric]=dict(mean_delta=float(np.mean(np.concatenate(groups))),family_bootstrap95=np.quantile(bootstrap,[.025,.975]).tolist())
 report['families']=len(fams);return report
opps=['v92','native','upper5','decrest','khiri','wardens']
for opp in opps:
 for arm in ['initial','trained']:pairs[arm+'-vs-'+opp]=summarize([c for c in cells if c['arm']==arm and c['opponent']==opp])
 comparisons[opp]=compare([opp])
comparisons['core_three']=compare(opps[:3]);comparisons['all_six']=compare(opps)
for arm in ['initial','trained']:pairs[arm+'-all_six']=summarize([c for c in cells if c['arm']==arm]);pairs[arm+'-core_three']=summarize([c for c in cells if c['arm']==arm and c['opponent'] in opps[:3]])
for name,v in plan['artifacts'].items():assert hashlib.sha256(Path(v['path']).read_bytes()).hexdigest()==v['sha256']
report=dict(scope='Fixed 160-game current-engine training block, 360 fresh matched DEVELOPMENT games, no reserved confirmation used',engine_hash='96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd',training=json.loads((r/'runs/tournament-engine3-01/status.json').read_text()),pairs=pairs,trained_minus_initial=comparisons,artifacts=plan['artifacts'],cells=cells,wall_seconds=runs['wall_seconds'],accounting_audit_passed=True,limitations=['Development maps previously exposed; 13 families and one fixed training seed schedule.','Six frozen bootstrap opponents: three related policies and three older weaker public policies; not representative of current top ladder.','No live or tournament superiority established.','Only upper strategic head trained; lower execution, combat, draft and shop remain frozen.','Bootstrap intervals descriptive and unadjusted for multiple comparisons; no superiority claim from a positive point estimate alone.'])
target=r.parent.parent/'outputs/rl-execution/ENGINE3_FIRST_RL_BLOCK_EVAL.json';target.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ['cells','artifacts','training']},indent=2))
