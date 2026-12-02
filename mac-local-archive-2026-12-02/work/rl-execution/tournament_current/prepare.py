from pathlib import Path
import json,hashlib,shutil
r=Path(__file__).resolve().parents[1];here=Path(__file__).parent
p=r/'native-tournament-actor';assert not p.exists();(p/'bots/submission').mkdir(parents=True);src=p/'bots/submission/src';shutil.copytree(r/'native-upper-actor/bots/submission/src',src)
for n in ('sdk','cmake'):(p/n).symlink_to(r/'current-runtime-project'/n,target_is_directory=True)
shutil.copyfile(r/'current-runtime-project/cambc.toml',p/'cambc.toml');shutil.copyfile(r/'native-upper-greedy/bots/submission/src/nn_weights.h',src/'nn_weights.h')
manifest=json.loads((r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text());reps={}
for m in sorted(manifest['maps'],key=lambda x:x['file']):
 if m['split']=='training':reps.setdefault(m['family'],m)
selected=sorted(reps.values(),key=lambda x:hashlib.sha256(('current-engine3-training-v1:'+x['family']).encode()).hexdigest());assert len(selected)==40
pairs=[['v92','native'],['v92','upper5'],['native','decrest'],['upper5','khiri'],['v92','wardens'],['native','upper5']]
schedule=[]
for i in range(5):
 maps=[]
 for j,m in enumerate(selected[8*i:8*i+8]):
  m=dict(m);m['opponents']=pairs[(8*i+j)%len(pairs)];maps.append(m)
 schedule.append({'cycle':i,'seed':111001+i,'maps':maps})
root=r/'runs/tournament-engine3-01';assert not root.exists();root.mkdir();(root/'schedule.json').write_text(json.dumps(schedule,indent=2)+'\n')
# Reuse the audited collector/learner contracts, with explicit current-runtime pinning.
s=(r/'native_pointer_reference/run_upper_batch.py').read_text().replace("source=r/'native-upper-actor/bots/submission/src'","source=r/'native-tournament-actor/bots/submission/src'")
s=s.replace("str(r/'.venv/bin/cambc')","str(r/'runtime-v5/cambc')")
needle="source=r/'native-tournament-actor/bots/submission/src'";assert needle in s
s=s.replace(needle,"opps.update({'upper5':r/'native_pointer_reference/upper5_greedy_deploy.wasm',**{name:project/('bots/jd-public-'+name+'-frozen/.cambc/build-release/bot-injected.wasm') for name in ['decrest','khiri','wardens']}})\n"+needle)
s=s.replace("for m in maps for o in opps for s in ('A','B')","for m in maps for o in m['opponents'] for s in ('A','B')")
needle="d=json.loads(stats.read_text())"
# Engine identity is checked before any training by the adapter below.
(here/'run_batch.py').write_text(s)
s=(r/'native_pointer_reference/adapt_upper.py').read_text();s=s.replace("assert len(engines)==1 and", "assert engines=={'96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'} and")
s=s.replace("from upper_rows import read","import sys\nsys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native_pointer_reference'))\nfrom upper_rows import read")
(here/'adapt.py').write_text(s)
s=(r/'native_pointer_reference/train_upper.py').read_text();s=s.replace('from qat_upper import NativeUpper',"import sys\nsys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native_pointer_reference'))\nfrom qat_upper import NativeUpper")
s=s.replace("meta=json.loads((a.data/'manifest.json').read_text());", "meta=json.loads((a.data/'manifest.json').read_text());assert meta['engine_sha256']=='96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd';")
(here/'train.py').write_text(s)
plan={'objective':'Broad tournament/Elo strength; Agent2 one frozen benchmark among six bootstrap policies','engine':'3.0.0','engine_hash':'96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd','cli':'5.0.0','sdk':'5.0.0','starting_header_sha256':hashlib.sha256((src/'nn_weights.h').read_bytes()).hexdigest(),'trainable_parameters':5200,'reward':'gamma1 terminal team outcome; zero baseline, fresh Adam on new balance, resume own Adam between cycles','training_games':160,'cycles':5,'games_per_cycle':32,'families':40,'selection':'Outcome-independent SHA ordering of existing training families; all map hashes still in current published pool','opponents':['v92','native','upper5','decrest','khiri','wardens'],'limitations':['Related self/native policies and older public policies are a bootstrap pool, not proof against current top ladder teams.','Existing target-command interface and lower encoders stay frozen; not a fully learned combat/draft bot.','No old-engine critic calibration borrowed.','No development feedback/checkpoint selection inside the five-cycle block.'],'evaluation':'After training, new-engine matched development comparisons and current-meta live validation before promotion. Fuel-outs must not worsen against matched baseline; do not optimize zero at strength cost.'}
(root/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');print(json.dumps(plan,indent=2))
