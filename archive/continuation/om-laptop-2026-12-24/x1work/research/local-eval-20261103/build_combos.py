from pathlib import Path
import shutil,subprocess,hashlib,json,concurrent.futures as cf
R=Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103'
for n,b in [('mf2bank','earlybank_v99'),('mf2vesper','v92vesper'),('mf2control','bank_off')]:
 t=R/'bots'/('eval1103_'+n);shutil.copytree(R/'bots'/('eval1103_'+b)/'src',t/'src',dirs_exist_ok=True)
 p=t/'src/x1_config.h';p.write_bytes(p.read_bytes().replace(b'#define X1_MAPFIT 0',b'#define X1_MAPFIT 1'));shutil.copyfile(R/'bots/eval1103_x3mf2/src/x1_mapfit.h',t/'src/x1_mapfit.h')
def build(n):
 p=subprocess.run([str(R.parent/'.venv/bin/cambc'),'build',str(R/'bots'/('eval1103_'+n)),'--release','--output',str(D/'builds'/('eval1103_'+n+'.wasm'))],capture_output=True,text=True);(D/'logs'/('build-'+n+'.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,n
 row={'bot':'eval1103_'+n,'wasm_sha256':hashlib.sha256((D/'builds'/('eval1103_'+n+'.wasm')).read_bytes()).hexdigest(),'source':{str(p.relative_to(R/'bots'/('eval1103_'+n))):hashlib.sha256(p.read_bytes()).hexdigest() for p in (R/'bots'/('eval1103_'+n)/'src').rglob('*') if p.is_file()}};print(n,row['wasm_sha256'],flush=True);return row
with cf.ThreadPoolExecutor(max_workers=2) as e:rows=list(e.map(build,['mf2bank','mf2vesper','mf2control']))
(D/'combo-build-manifest.json').write_text(json.dumps(rows,indent=2))
