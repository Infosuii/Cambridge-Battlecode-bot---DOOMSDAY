from pathlib import Path
import concurrent.futures as cf
import hashlib,json,subprocess,time
ROOT=Path(__file__).resolve().parents[1];project=ROOT/'mac-project';out=ROOT/'runs/head-update01-dev';out.mkdir(exist_ok=False)
manifest=json.loads((Path(__file__).parent/'map_manifest.json').read_text());maps=[m for m in manifest['maps'] if m['split']=='development']
bots={'head0':ROOT/'head-real-batch/head0.wasm','head1':ROOT/'head-integration-review/compiled.wasm','native':project/'bots/jd-a2-seed-e3/.cambc/build-release/bot-injected.wasm'}
opp=project/'bots/v92/.cambc/build-release/bot-injected.wasm';cli=ROOT/'.venv/bin/cambc'
plan={'candidate_hashes':{k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in bots.items()},'opponent_hash':hashlib.sha256(opp.read_bytes()).hexdigest(),'opponent_kind':'canonical SDK release artifact, v92 bot-injected.wasm; training opponent was separately pinned raw artifact','maps':maps,'split':'development','fuel':100000,'source_ref':'fcf889ae35b9822749b5bc1da4cbc912f50cdb92'}
for m in maps:assert hashlib.sha256((project/'maps'/m['file']).read_bytes()).hexdigest()==m['sha256']
(out/'plan.json').write_text(json.dumps(plan,indent=2))
def run(cell):
 name,m,side=cell;key=name+'-'+m['file'].replace('.map26a','')+'-'+side;directory=out/key;stats=out/(key+'.json')
 a=['--label',name,'--language','cpp',str(bots[name])];b=['--label','v92-sdk-release','--language','cpp',str(opp)]
 if side=='B':a,b=b,a
 cmd=[str(cli),'__run-match','--rounds','2000','--map',str(project/'maps'/m['file']),'--outdir',str(directory),'--statistics',str(stats),'--json','--fuel-quantum','100000','--log-limit','67108864',*a,'--',*b]
 r=subprocess.run(cmd,cwd=project,capture_output=True,text=True,timeout=900)
 row=dict(candidate=name,map=m['file'],map_sha256=m['sha256'],family=m['family'],side=side,returncode=r.returncode,stats=str(stats),raw=str(directory))
 if r.returncode:row['error']=r.stderr[-2000:]
 print(key+' '+str(r.returncode),flush=True);return row
start=time.perf_counter()
with cf.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,[(n,m,s) for n in bots for m in maps for s in ('A','B')]))
assert all(hashlib.sha256(v.read_bytes()).hexdigest()==plan['candidate_hashes'][k] for k,v in bots.items())
(out/'runs.json').write_text(json.dumps(dict(wall_seconds=time.perf_counter()-start,games=rows),indent=2))
assert all(x['returncode']==0 for x in rows)
