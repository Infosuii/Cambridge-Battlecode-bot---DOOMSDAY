"""Prepare a fixed 1,024-game continuation without development-based checkpoint selection."""
from pathlib import Path
import json,hashlib,shutil
r=Path(__file__).resolve().parents[1];here=Path(__file__).parent;root=r/'runs/tournament-engine3-02';project=r/'native-tournament-actor02'
assert not root.exists() and not project.exists();status=json.loads((r/'runs/tournament-engine3-01/status.json').read_text());assert status['stage']=='training_complete_not_validated'
(project/'bots/submission').mkdir(parents=True);shutil.copytree(r/'native-tournament-actor/bots/submission/src',project/'bots/submission/src');shutil.copyfile(status['latest_header'],project/'bots/submission/src/nn_weights.h')
for name in ['sdk','cmake']:(project/name).symlink_to(r/'current-runtime-project'/name,target_is_directory=True)
shutil.copyfile(r/'current-runtime-project/cambc.toml',project/'cambc.toml')
manifest=json.loads((r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text());families={}
for m in manifest['maps']:
 if m['split']=='training':families.setdefault(m['family'],[]).append(m)
assert len(families)==40 and sum(map(len,families.values()))==50
pairs=[['v92','native'],['native','upper5'],['v92','rl160'],['native','rl160'],['upper5','rl160'],['native','decrest'],['v92','khiri'],['rl160','wardens']]
schedule=[];seen={}
for cycle in range(32):
 epoch=cycle//5;order=sorted(families,key=lambda f:hashlib.sha256(('engine3-block02-family:'+str(epoch)+':'+f).encode()).hexdigest());batch=order[(cycle%5)*8:(cycle%5+1)*8];maps=[]
 for j,f in enumerate(batch):
  options=sorted(families[f],key=lambda m:m['sha256']);visit=seen.get(f,0);m=dict(options[visit%len(options)]);seen[f]=visit+1;m['opponents']=pairs[(cycle*8+j+epoch)%len(pairs)];maps.append(m)
 schedule.append(dict(cycle=cycle,seed=121001+cycle,maps=maps))
assert sum(len(x['maps'])*4 for x in schedule)==1024
root.mkdir();(root/'schedule.json').write_text(json.dumps(schedule,indent=2)+'\n')
plan={'objective':'Broad tournament strength; fixed continuation, not opponent-specific optimization','engine_hash':status['engine_hash'],'starting_checkpoint':status['latest_checkpoint'],'starting_header':status['latest_header'],'starting_header_sha256':hashlib.sha256(Path(status['latest_header']).read_bytes()).hexdigest(),'training_games':1024,'cycles':32,'games_per_cycle':32,'policy_seeds':[s['seed'] for s in schedule],'families':40,'map_files':50,'opponents':['v92','native','upper5','rl160','decrest','khiri','wardens'],'opponent_plan':'Fixed eight pair rotations; 13/16 slots close frozen policies, 3/16 older public policies; include frozen RL160 to avoid chasing only nativeAgent2.','training':'Resume RL160 full precision master + Adam; same gamma1 terminal reward, fixed zero baseline,5200params, two QAT PPO steps per batch.','checkpoint_policy':'Retain every completed checkpoint. No intermediate development feedback or best-checkpoint selection. Evaluate fixed final endpoint after1024; incomplete/failed batch stops for diagnosis, never silently drops games.','limitations':['Not end-to-end RL: combat/shop/draft/executor frozen.','Frozen opponent pool has limited strategic diversity; no top-ladder claim.','Additional games and changed fixed opponent mixture are one experiment, not a pure sample-size comparison.','One continuation seed schedule; no guarantee of substantial improvement.'],'storage':'Preserve all audited datasets and checkpoints; retain raw logs pending accounting review, stop with actionable status if disk has less than8GiB free.'}
(root/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
s=(here/'run_batch.py').read_text().replace("source=r/'native-tournament-actor/bots/submission/src'","source=r/'native-tournament-actor02/bots/submission/src'");s=s.replace("source=r/'native-tournament-actor02/bots/submission/src'","opps['rl160']=r/'tournament_current/trained_greedy.wasm'\nsource=r/'native-tournament-actor02/bots/submission/src'")
(here/'run_batch02.py').write_text(s)
s=(here/'run.py').read_text().replace("root=r/'runs/tournament-engine3-01'","root=r/'runs/tournament-engine3-02'").replace("r/'native-tournament-actor/bots/submission/src'","r/'native-tournament-actor02/bots/submission/src'").replace("project=r/'native-tournament-actor'","project=r/'native-tournament-actor02'").replace("checkpoint=None","checkpoint=Path(json.loads((root/'plan.json').read_text())['starting_checkpoint'])").replace("here/'run_batch.py'","here/'run_batch02.py'")
s=s.replace("for spec in schedule:\n", "for spec in schedule:\n  if shutil.disk_usage(root).free < 8*1024**3:raise RuntimeError('Less than8GiB free; preserve completed data, need storage review')\n")
(here/'run02.py').write_text(s)
print(json.dumps({k:v for k,v in plan.items() if k!='policy_seeds'},indent=2))
