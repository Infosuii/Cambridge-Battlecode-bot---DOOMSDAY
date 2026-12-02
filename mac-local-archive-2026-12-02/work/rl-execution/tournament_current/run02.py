from pathlib import Path
import subprocess,json,time,shutil,re,traceback
r=Path(__file__).resolve().parents[1];here=Path(__file__).parent;root=r/'runs/tournament-engine3-02';src=r/'native-tournament-actor02/bots/submission/src';project=r/'native-tournament-actor02';schedule=json.loads((root/'schedule.json').read_text());statuspath=root/'status.json';assert not statuspath.exists()
status={'stage':'preparing','completed':[],'engine_hash':'96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'};start=time.monotonic();header=src/'nn_weights.h';checkpoint=Path(json.loads((root/'plan.json').read_text())['starting_checkpoint'])

def save():
 status['elapsed_seconds']=time.monotonic()-start;statuspath.write_text(json.dumps(status,indent=2)+'\n');print(status['stage'],flush=True)
def command(args,log,cwd=None):
 with open(log,'w') as f:p=subprocess.run(list(map(str,args)),cwd=cwd or r.parent.parent,stdout=f,stderr=subprocess.STDOUT,timeout=1800)
 if p.returncode:raise RuntimeError(str(log)+' exit '+str(p.returncode))
save()
try:
 for spec in schedule:
  if shutil.disk_usage(root).free < 8*1024**3:raise RuntimeError('Less than8GiB free; preserve completed data, need storage review')
  folder=root/('cycle'+str(spec['cycle']));folder.mkdir();(folder/'maps.json').write_text(json.dumps(spec['maps'],indent=2)+'\n')
  if header!=src/'nn_weights.h':shutil.copyfile(header,src/'nn_weights.h')
  f=src/'nnrec.cpp';s,n=re.subn(r'#define CLNA_SEED \d+ // JD_CYCLE_SEED','#define CLNA_SEED '+str(spec['seed'])+' // JD_CYCLE_SEED',f.read_text());assert n==1;f.write_text(s)
  status.update(stage='compiling',cycle=spec['cycle']);save();command([r/'runtime-v5/cambc','build','submission','--release','--output',project/'compiled.wasm'],folder/'compile.log',cwd=project)
  status['stage']='collecting';save();raw=folder/'raw';command([r/'.venv/bin/python',here/'run_batch02.py','--maps',folder/'maps.json','--run',raw,'--wasm',project/'compiled.wasm','--header',src/'nn_weights.h','--seed',spec['seed']],folder/'collect.log')
  status['stage']='auditing';save();data=folder/'data';command([r/'.venv/bin/python',here/'adapt.py','--rawroot',raw,'--out',data,'--header',raw/'policy_header.h'],folder/'audit.log')
  status['stage']='training';save();args=[r/'.venv/bin/python',here/'train.py','--data',data,'--header',raw/'policy_header.h','--map-manifest',r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json','--out',folder/'update']
  if checkpoint:args+=['--checkpoint',checkpoint]
  command(args,folder/'train.log');rep=json.loads((folder/'update/update_report.json').read_text());status['completed'].append({'cycle':spec['cycle'],'decisions':rep['decisions'],'accepted_updates':rep['accepted_updates'],'header_sha256':rep['export']['export_sha256']});checkpoint=folder/'update/upper.pt';header=folder/'update/nn_weights.h';status['latest_checkpoint']=str(checkpoint);status['latest_header']=str(header);save()
 status['stage']='training_complete_not_validated';save()
except Exception as e:
 status.update(stage='failed',error=str(e));save();traceback.print_exc();raise
