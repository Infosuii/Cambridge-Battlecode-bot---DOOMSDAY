"""Single live-bot learning line. Require verified source before training."""
from pathlib import Path
import argparse,json,subprocess,time,shutil,re,hashlib,traceback,fcntl,os
r = Path(__file__).resolve().parents[1]
here = Path(__file__).parent
ap = argparse.ArgumentParser()
ap.add_argument('--collect-only', action='store_true')
ap.add_argument('--run-root', type=Path, default=r/'runs/live-v108-learning01')
ap.add_argument('--project', type=Path, default=r/'active-bot')
args = ap.parse_args()
root = args.run_root.resolve()
project = args.project.resolve()
src = project/'bots/submission/src'
lock=(root/'controller.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);lock.seek(0);lock.truncate();lock.write(str(os.getpid())+'\n');lock.flush()
plan=json.loads((root/'plan.json').read_text());schedule=json.loads((root/'schedule.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(project/'active_release.wasm')=='f71bbe3bde4be15088114c189a4df8f1512e134446f03b0489cf400dc0c94b09'
identity=project/'BASE_IDENTITY_CONFIRMED.json'
if not args.collect_only:
 assert identity.exists(), 'Verified v108 source required before training'
 ack=json.loads(identity.read_text())
 assert ack['local_release_wasm_sha256']==sha(project/'active_release.wasm') and ack['version']==108
 from zipfile import ZipFile
 archive=Path(ack['source_zip'])
 assert sha(archive)==ack['source_zip_sha256']
 with ZipFile(archive) as z:
  assert set(z.namelist())=={'src/'+p.name for p in src.iterdir() if p.is_file()}
  assert all((src.parent/n).read_bytes()==z.read(n) for n in z.namelist())
statepath=root/'status.json';prior=json.loads(statepath.read_text()) if statepath.exists() else None
if prior:assert prior['stage']=='collector_audit_complete_waiting_identity' and not args.collect_only
status={'stage':'preparing_collector' if args.collect_only else 'preparing_training','completed':[],'engine_hash':plan['engine_hash'],'reported_live_version':108,'identity_confirmed':identity.exists()};start=time.monotonic();checkpoint=None;header=Path(plan['starting_header']);common=src/'common.h';canonical_common=common.read_text()
assert '#define JD_NATIVE_LOG 0' in canonical_common and '#define JD_NATIVE_DET 1' in canonical_common
source_before_run = {name: (src/name).read_bytes() for name in ('common.h', 'nnrec.cpp', 'nn_weights.h')}

def save():
 status['elapsed_seconds']=time.monotonic()-start;statepath.write_text(json.dumps(status,indent=2)+'\n');print(status['stage'],flush=True)
def command(cmd,log,cwd=None):
 with open(log,'w') as f:p=subprocess.run(list(map(str,cmd)),cwd=cwd or r.parent.parent,stdout=f,stderr=subprocess.STDOUT,timeout=1800)
 if p.returncode:raise RuntimeError(str(log)+' exit '+str(p.returncode))
save()
try:
 for spec in (schedule[:1] if args.collect_only else schedule):
  if (root/'STOP_AFTER_BATCH').exists():
   status.update(stage='stopped_at_batch_boundary',reason='Explicit steering stop marker; checkpoints and data retained');save();break
  if shutil.disk_usage(root).free<8*1024**3:raise RuntimeError('Storage below8GiB; preserve data and stop')
  folder=root/('cycle'+str(spec['cycle']));status['cycle']=spec['cycle']
  if folder.exists():
   assert spec['cycle']==0 and prior and (folder/'data/manifest.json').exists() and not (folder/'update').exists()
   header=folder/'raw/policy_header.h';assert sha(header)==plan['starting_header_sha256']
  else:
   folder.mkdir();(folder/'maps.json').write_text(json.dumps(spec['maps'],indent=2)+'\n')
   if header!=src/'nn_weights.h':shutil.copyfile(header,src/'nn_weights.h')
   common.write_text(canonical_common.replace('#define JD_NATIVE_LOG 0','#define JD_NATIVE_LOG 1').replace('#define JD_NATIVE_DET 1','#define JD_NATIVE_DET 0'))
   f=src/'nnrec.cpp';s,n=re.subn(r'#define CLNA_SEED \d+ // JD_CYCLE_SEED','#define CLNA_SEED '+str(spec['seed'])+' // JD_CYCLE_SEED',f.read_text());assert n==1;f.write_text(s)
   status['stage']='compiling';save();command([r/'runtime-v5/cambc','build','submission','--release','--output',project/'collector.wasm'],folder/'compile.log',project)
   status['stage']='collecting';save();command([r/'.venv/bin/python',here/'collect.py','--maps',folder/'maps.json','--run',folder/'raw','--wasm',project/'collector.wasm','--header',src/'nn_weights.h','--seed',spec['seed'],'--source-project',project],folder/'collect.log')
   if isinstance(plan['opponents'], dict):
    actual = json.loads((folder/'raw/plan.json').read_text())['opponents']
    expected = {name for m in spec['maps'] for name in m['opponents']}
    assert {name: entry['sha256'] for name, entry in actual.items()} == {
     name: plan['opponents'][name] for name in expected
    }
   common.write_text(canonical_common)
   status['stage']='auditing';save();command([r/'.venv/bin/python',r/'tournament_current/adapt.py','--rawroot',folder/'raw','--out',folder/'data','--header',folder/'raw/policy_header.h'],folder/'audit.log')
  if args.collect_only:
   status.update(stage='collector_audit_complete_waiting_identity',collected_games=32,collection_report=str(folder/'data/collection_report.json'));save();break
  status['stage']='training';save();cmd=[r/'.venv/bin/python',r/'tournament_current/train.py','--data',folder/'data','--header',folder/'raw/policy_header.h','--map-manifest',r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json','--out',folder/'update']
  if checkpoint:cmd+=['--checkpoint',checkpoint]
  command(cmd,folder/'train.log');rep=json.loads((folder/'update/update_report.json').read_text());checkpoint=folder/'update/upper.pt';header=folder/'update/nn_weights.h';status['completed'].append({'cycle':spec['cycle'],'decisions':rep['decisions'],'accepted_updates':rep['accepted_updates'],'header_sha256':rep['export']['export_sha256']});status.update(latest_checkpoint=str(checkpoint),latest_header=str(header));save()
 else:status['stage']='training_complete_not_validated';save()
except Exception as e:
 status.update(stage='failed',error=str(e));save();traceback.print_exc();raise
finally:
 for name, original_bytes in source_before_run.items():
  (src/name).write_bytes(original_bytes)
