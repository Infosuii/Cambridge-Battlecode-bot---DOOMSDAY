from pathlib import Path
import json,shutil,subprocess,hashlib,zipfile
r=Path(__file__).resolve().parents[1];status=json.loads((r/'runs/tournament-engine3-01/status.json').read_text());assert status['stage']=='training_complete_not_validated'
p=r/'native-tournament-deploy';assert not p.exists();src=p/'bots/submission/src';src.parent.mkdir(parents=True);shutil.copytree(r/'native-upper-greedy/bots/submission/src',src)
with zipfile.ZipFile(r.parent.parent/'outputs/rl-execution/JD-upper5-greedy-test.zip') as z:
 for n in z.namelist():assert z.read(n)==(src/n.removeprefix('src/')).read_bytes()
for name in ('sdk','cmake'):(p/name).symlink_to(r/'current-runtime-project'/name,target_is_directory=True)
shutil.copyfile(r/'current-runtime-project/cambc.toml',p/'cambc.toml');art={}
for arm,header in [('initial',r/'native-upper-greedy/bots/submission/src/nn_weights.h'),('trained',Path(status['latest_header']))]:
 shutil.copyfile(header,src/'nn_weights.h');out=r/'tournament_current'/(arm+'_greedy.wasm')
 with open(r/'runs/tournament-engine3-01'/(arm+'_release_build.log'),'w') as log:z=subprocess.run([str(r/'runtime-v5/cambc'),'build','submission','--release','--output',str(out)],cwd=p,stdout=log,stderr=subprocess.STDOUT,timeout=900)
 assert z.returncode==0
 art[arm]={'path':str(out),'wasm_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'header_sha256':hashlib.sha256(header.read_bytes()).hexdigest()}
(r/'tournament_current/deployment_artifacts.json').write_text(json.dumps({'engine_version':'3.0.0','sdk_version':'5.0.0','artifacts':art,'source_contract':'Exact v107 source except nn_weights.h, both compiledSDK5 for matched comparison; separate originalSDK4v107 artifact retained'},indent=2)+'\n');print(json.dumps(art,indent=2))
