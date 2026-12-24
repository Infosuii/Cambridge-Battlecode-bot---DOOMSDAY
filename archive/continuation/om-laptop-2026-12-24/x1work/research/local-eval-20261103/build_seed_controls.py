import pathlib,shutil,subprocess,json,hashlib
R=pathlib.Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103';rows=[]
for name,base in [('x3mf_s2','eval1103_x3mf'),('v86h_s2','v86h')]:
 dst=R/'bots'/('eval1103_'+name);shutil.copytree(R/'bots'/base/'src',dst/'src',dirs_exist_ok=True)
 p=dst/'src/common.h';s=p.read_bytes();assert b'#define NOVA_SEED 1' in s;s=s.replace(b'#define NOVA_SEED 1',b'#define NOVA_SEED 2');p.write_bytes(s)
 w=D/'builds'/('eval1103_'+name+'.wasm');p=subprocess.run([str(R.parent/'.venv/bin/cambc'),'build',str(dst),'--release','--output',str(w)],capture_output=True,text=True);(D/'logs'/('build-'+name+'.log')).write_text(p.stdout+p.stderr);assert p.returncode==0
 rows.append({'bot':'eval1103_'+name,'wasm_sha256':hashlib.sha256(w.read_bytes()).hexdigest(),'source':{str(p.relative_to(dst)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (dst/'src').rglob('*') if p.is_file()}});print(name,rows[-1]['wasm_sha256'],flush=True)
(D/'seed-control-build-manifest.json').write_text(json.dumps(rows,indent=2))
