"""Prepare a fixed 1,024-game continuation without development-based checkpoint selection."""
from pathlib import Path
import json,hashlib,shutil
r=Path(__file__).resolve().parents[1];root=r/'runs/live-v108-learning01';project=r/'active-bot'
assert not root.exists() and project.exists()
status={'latest_checkpoint':None,'latest_header':str(project/'bots/submission/src/nn_weights.h'),'engine_hash':'96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'}
assert hashlib.sha256(Path(status['latest_header']).read_bytes()).hexdigest()=='6661d16ace9971334ba646993729560f77bec507d4191e7527201f3e2ab21862'
manifest=json.loads((r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text());families={}
for m in manifest['maps']:
 if m['split']=='training':families.setdefault(m['family'],[]).append(m)
assert len(families)==40 and sum(map(len,families.values()))==50
pairs=[['v92','native'],['native','upper5'],['v92','live108'],['native','live108'],['upper5','live108'],['native','decrest'],['v92','khiri'],['live108','wardens']]
schedule=[];seen={}
for cycle in range(32):
 epoch=cycle//5;order=sorted(families,key=lambda f:hashlib.sha256(('live108-learning01-family:'+str(epoch)+':'+f).encode()).hexdigest());batch=order[(cycle%5)*8:(cycle%5+1)*8];maps=[]
 for j,f in enumerate(batch):
  options=sorted(families[f],key=lambda m:m['sha256']);visit=seen.get(f,0);m=dict(options[visit%len(options)]);seen[f]=visit+1;m['opponents']=pairs[(cycle*8+j+epoch)%len(pairs)];maps.append(m)
 schedule.append(dict(cycle=cycle,seed=131001+cycle,maps=maps))
assert sum(len(x['maps'])*4 for x in schedule)==1024
root.mkdir();(root/'schedule.json').write_text(json.dumps(schedule,indent=2)+'\n')
plan={'objective':'One live bot line: train exact live108 source/runtime/weights for broad tournament strength','engine_hash':status['engine_hash'],'starting_checkpoint':None,'starting_header':status['latest_header'],'starting_header_sha256':hashlib.sha256(Path(status['latest_header']).read_bytes()).hexdigest(),'training_games':1024,'cycles':32,'games_per_cycle':32,'policy_seeds':[s['seed'] for s in schedule],'families':40,'map_files':50,'opponents':['v92','native','upper5','live108','decrest','khiri','wardens'],'opponent_plan':'Fixed eight pair rotations; 13/16 slots close frozen policies, 3/16 older public policies; include frozen live108 to avoid chasing only nativeAgent2.','training':'Start exact live108 weights, fresh Adam; same gamma1 terminal reward, fixed zero baseline,5200params, two QAT PPO steps per batch.','checkpoint_policy':'Retain every completed checkpoint. No intermediate development feedback or best-checkpoint selection. Evaluate fixed final endpoint after1024; incomplete/failed batch stops for diagnosis, never silently drops games.','limitations':['Not end-to-end RL: combat/shop/draft/executor frozen.','Frozen opponent pool has limited strategic diversity; no top-ladder claim.','Additional games and changed fixed opponent mixture are one experiment, not a pure sample-size comparison.','One continuation seed schedule; no guarantee of substantial improvement.'],'storage':'Preserve all audited datasets and checkpoints; retain raw logs pending accounting review, stop with actionable status if disk has less than8GiB free.'}
(root/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
print(json.dumps({k:v for k,v in plan.items() if k!='policy_seeds'},indent=2))
