"""Frozen matched evaluation of initial/learned native-query deployment policies."""
from pathlib import Path
import concurrent.futures as cf,hashlib,json,subprocess,time
r=Path(__file__).resolve().parents[1];project=r/'mac-project';out=r/'runs/tournament-engine3-dev01';assert not out.exists();out.mkdir()
manifest=json.loads((r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text());maps=[m for m in manifest['maps'] if m['split']=='development'];assert len(maps)==15
bots={'initial':r/'tournament_current/initial_greedy.wasm','trained':r/'tournament_current/trained_greedy.wasm','upper5':r/'native_pointer_reference/upper5_greedy_release.wasm','native':project/'bots/jd-a2-seed-e3/.cambc/build-release/bot-injected.wasm','v92':project/'bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm'}
bots.update({name:project/('bots/jd-public-'+name+'-frozen/.cambc/build-release/bot-injected.wasm') for name in ['decrest','khiri','wardens']})
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for m in maps:assert sha(project/'maps'/m['file'])==m['sha256']
pairs=[(a,b) for a in ('initial','trained') for b in ('v92','native','upper5','decrest','khiri','wardens')]
selected=[]
plan=dict(schema='jd-current-engine3-development-eval-v1',pairs=pairs,maps=maps,artifacts={k:dict(path=str(p),sha256=sha(p)) for k,p in bots.items()},fuel=100000,round_cap=2000,scope='Freshengine3 fixed post160game training DEVELOPMENT checkpoint, sixfrozenbootstrap opponents; not currenttopteam or sealed confirmation',policy='Initial/trained exactsamegreedydeployment code/SDK5/reserve1000; trained addsfive32game currentengine QATPPOcycles. No testfeedback insidetrainingblock.',latest_agent2_branch='6c2244e268e36aa37819e4f6002b8820ba21e48a',opponent_limit='Sixfrozenbootstrap policies, three related and three olderweaker public policies. Report opponents separately; do not hide coreopponent regression in saturatedpublic wins.',public_maps=selected,extra_public_pairs=0)
(out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
def run(cell):
 candidate,opponent,m,side=cell;name=candidate+'-vs-'+opponent+'-'+m['file'].split('.')[0]+'-'+side;directory=out/name;stats=out/(name+'.json')
 a=['--label',candidate,'--language','cpp',str(bots[candidate])];b=['--label',opponent,'--language','cpp',str(bots[opponent])]
 if side=='B':a,b=b,a
 cmd=[str(r/'runtime-v5/cambc'),'__run-match','--rounds','2000','--map',str(project/'maps'/m['file']),'--outdir',str(directory),'--statistics',str(stats),'--json','--fuel-quantum','100000','--log-limit','0',*a,'--',*b]
 st=time.monotonic();p=subprocess.run(cmd,cwd=project,capture_output=True,text=True,timeout=900)
 row=dict(candidate=candidate,opponent=opponent,map=m['file'],map_sha256=m['sha256'],family=m['family'],side=side,returncode=p.returncode,seconds=time.monotonic()-st,stats=str(stats))
 if p.returncode:row['error']=p.stderr[-1500:]
 else:
  d=json.loads(stats.read_text());assert d['match']['engineBuildHash']=='96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd';row['diagnostics']=d['diagnostics']
  if d['diagnostics']['detailedCaptureComplete'] and not any(d['diagnostics']['botFaults'].values()):
   # Rich engine statistics retained. Discard generated replay/capture blobs
   # only for verified successful cases to keep evaluation storage small.
   for f in directory.iterdir():
    if f.is_file():f.unlink()
   directory.rmdir();row['raw_capture_discarded']=True
 print(name+' '+str(p.returncode),flush=True);return row
st=time.monotonic()
cells=[(a,b,m,s) for a,b in pairs for m in maps for s in ('A','B')]
rows=[]
with cf.ThreadPoolExecutor(max_workers=2) as pool:
 for row in pool.map(run,cells):
  rows.append(row)
  (out/'progress.json').write_text(json.dumps(dict(completed=len(rows),planned=len(cells),elapsed_seconds=time.monotonic()-st,last=row),indent=2)+'\n')
for name,p in bots.items():assert sha(p)==plan['artifacts'][name]['sha256']
(out/'runs.json').write_text(json.dumps(dict(wall_seconds=time.monotonic()-st,games=rows),indent=2)+'\n');assert all(x['returncode']==0 for x in rows)
