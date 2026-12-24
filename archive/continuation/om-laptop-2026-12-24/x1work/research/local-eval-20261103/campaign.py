"""Run frozen builds through the official dz harness; finished cells are immutable."""
import os,sys,subprocess,json,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; EXP=ROOT/'research/local-eval-20261103'; PY=ROOT.parent/'.venv/bin/python'
os.chdir(ROOT)
env=dict(os.environ,DZ_CAMBC=str(ROOT.parent/'.venv/bin/cambc'),DZ_MAX_PARALLEL='18',WORKERS='18')
def run(bot,opp,maps='pool'):
 name=f'ce1103-{bot}-{opp}-{maps}'
 if (ROOT/'research/dz/runs'/name/'results.json').exists():return
 cmd=[str(PY),'tools/dz.py','smoke','--name',name,'--pool','--map-dir',{'pool':'maps/ladder-pool','styled':'maps/x1-unseen','maze':'maps/x1-maze'}[maps],'--opponent',opp,'--candidate-bot','eval1103_'+bot,'--candidate-wasm',str(EXP/'builds'/f'eval1103_{bot}.wasm'),'--opponent-wasm',str(EXP/'builds'/f'{opp if opp in ("v86h","x1bru") else "eval1103_"+opp}.wasm'),'--workers','18']
 with (EXP/'schedule.jsonl').open('a') as f:f.write(json.dumps({'name':name,'command':cmd,'start':time.time()})+'\n')
 with (EXP/'logs'/f'{name}.log').open('w') as f:p=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT)
 result=ROOT/'research/dz/runs'/name/'results.json'
 if not result.exists():raise RuntimeError(f'{name} failed {p.returncode}; see log')
 r=json.loads(result.read_text());print(name,r['wins'],r['games'],'faults',r['faults'],'fuel',r['fuel_outs'],flush=True)
if __name__=='__main__':
 stage=sys.argv[1]
 if stage=='A':
  for bot in ['earlybank_v99','x3mf2','v92vesper']:run(bot,'v92')
 elif stage=='B':
  for opp in ['v86h','x1bru','x3mf']:
   for bot in ['v92','earlybank_v99','x3mf2','v92vesper']:
    # x3mf-v92 exists already; invert that verified evidence for this matchup.
    if bot=='v92' and opp=='x3mf':continue
    run(bot,opp)
 elif stage=='C':
  for maps in ['styled','maze']:
   for bot in ['v92','earlybank_v99','x3mf2','v92vesper','x3mf']:run(bot,'v86h',maps)
 else:raise ValueError(stage)
