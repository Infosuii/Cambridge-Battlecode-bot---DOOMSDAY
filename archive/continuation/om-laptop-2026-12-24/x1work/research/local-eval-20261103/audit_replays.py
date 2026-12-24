import json,subprocess,os,concurrent.futures as cf
from pathlib import Path
R=Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103';OUT=D/'replay-audits';OUT.mkdir(exist_ok=True);PY=R.parent/'.venv/bin/python'
env=dict(os.environ,NFS_REPLAY_ENGINE='2.0.0',NFS_REPLAY_ASSETS=str(next((Path.home()/'.cache/cambc/assets').glob('*/visualiser/assets'))))
cases=[]
for mp,sd in [('00ribs','A'),('00ribs','B'),('01gold-rush','A'),('01gold-rush','B')]:
 for run in ['x1g-mf-g5070-pool-v92-01','ce1103-x3mf2-v92-pool']:cases.append((run,mp,sd))
for mp,sd in [('00vault','B'),('01starfish','A')]:
 for run in ['ce1103-earlybank_v99-v92-pool','x1g-mf-g5070-pool-v92-01']:cases.append((run,mp,sd))
for sd in ['A','B']:
 for run in ['ce1103-v92vesper-v92-pool','x1g-mf-g5070-pool-v92-01']:cases.append((run,'03showdown',sd))
def audit(case):
 run,mp,sd=case;name=f'{run}__{mp}-{sd}';p=OUT/(name+'.repl26a');out=OUT/(name+'.json')
 if out.exists():return
 log=subprocess.run([str(PY),'tools/dz_extract_replay.py','--run',run,'--map',mp,'--side',sd,'--output',str(p)],cwd=R,capture_output=True,text=True)
 if log.returncode:raise RuntimeError(log.stderr)
 log=subprocess.run(['node','tools/replay/fight_review.mjs',str(out),str(p)],cwd=R,env=env,capture_output=True,text=True)
 (OUT/(name+'.log')).write_text(log.stdout+log.stderr)
 if log.returncode:raise RuntimeError(log.stderr[-1000:])
 print(name,'ok',flush=True)
with cf.ThreadPoolExecutor(max_workers=2) as e:list(e.map(audit,cases))
(D/'replay-selection.json').write_text(json.dumps(cases,indent=2))
