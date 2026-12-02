from pathlib import Path
import concurrent.futures as cf
import hashlib,json,subprocess,time
ROOT=Path(__file__).resolve().parents[1];project=ROOT/'mac-project';out=ROOT/'runs/head-initial-mac16';out.mkdir(exist_ok=True)
selected=json.loads((Path(__file__).parent/'maps.json').read_text());wasm=ROOT/'head-integration-review/compiled.wasm';opp=project/'bots/v92/.cambc/build-release/bot.wasm';cli=ROOT/'.venv/bin/cambc'
for m in selected:
 assert hashlib.sha256((project/'maps'/m['file']).read_bytes()).hexdigest()==m['sha256']
plan={'source_ref':'fcf889ae35b9822749b5bc1da4cbc912f50cdb92','candidate_wasm_sha256':hashlib.sha256(wasm.read_bytes()).hexdigest(),'opponent_wasm_sha256':hashlib.sha256(opp.read_bytes()).hexdigest(),'maps':selected,'build':'release','fuel':100000,'host':'MacM2 SDK4 wasi33','guard':50000,'policy':'clna-head-v1-init1104-14960dd8be0d'}
(out/'plan.json').write_text(json.dumps(plan,indent=2))
def run(cell):
 m,side=cell;name=m['file'].replace('.map26a','')+'-'+side;directory=out/name;stats=out/(name+'.json')
 if directory.exists() or stats.exists():raise ValueError('refuse overwriting cell '+name)
 a=['--label','head0-mac','--language','cpp',str(wasm)];b=['--label','v92-fixed','--language','cpp',str(opp)]
 if side=='B':a,b=b,a
 cmd=[str(cli),'__run-match','--rounds','2000','--map',str(project/'maps'/m['file']),'--outdir',str(directory),'--statistics',str(stats),'--json','--fuel-quantum','100000','--log-limit','67108864',*a,'--',*b]
 start=time.perf_counter();r=subprocess.run(cmd,cwd=project,capture_output=True,text=True,timeout=900)
 result={'map':m['file'],'side':side,'wall_seconds':time.perf_counter()-start,'returncode':r.returncode,'stats':str(stats),'raw':str(directory)}
 if r.returncode:result['error']=r.stderr[-2000:]
 print(json.dumps(result),flush=True);return result
start=time.perf_counter()
with cf.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,[(m,s) for m in selected for s in ('A','B')]))
(out/'run_results.json').write_text(json.dumps({'wall_seconds':time.perf_counter()-start,'games':results},indent=2))
assert all(x['returncode']==0 for x in results)
