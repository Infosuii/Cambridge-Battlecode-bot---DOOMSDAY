import pathlib,shutil,re,subprocess,json,hashlib,concurrent.futures as cf
R=pathlib.Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103';CLI=R.parent/'.venv/bin/cambc'
def copy(name,base,changes):
 t=R/'bots'/('eval1103_'+name);shutil.copytree(R/'bots'/('eval1103_'+base)/'src',t/'src',dirs_exist_ok=True)
 for file,old,new in changes:
  p=t/'src'/file;s=p.read_bytes();assert old.encode() in s,(name,file,old);p.write_bytes(s.replace(old.encode(),new.encode()))
 return name
jobs=[]
for n in ['v92','earlybank_v99','x3mf2','v92vesper']:
 jobs.append(copy(n+'_s2',n,[('common.h','#define NOVA_SEED 1','#define NOVA_SEED 2')]))
for name,base,changes in [
 ('bank_off','earlybank_v99',[('x1_config.h','#define X1_PORTFOLIO 1','#define X1_PORTFOLIO 0')]),
 ('vesper_off','v92vesper',[('x1_config.h','#define X1_DRAFT_WIN 1','#define X1_DRAFT_WIN 0')]),
 ('mf2_off','x3mf2',[('x1_config.h','#define X1_MAPFIT 1','#define X1_MAPFIT 0')]),
 ('atlas','earlybank_v99',[('x1_config.h','#define X1_ATLAS 0','#define X1_ATLAS 2')]),
 ('bankvesper','v92vesper',[('x1_config.h','#define X1_PORTFOLIO 0','#define X1_PORTFOLIO 1'),('x1_config.h','#define X1_PORTFOLIO_FORCE -1','#define X1_PORTFOLIO_FORCE 4')])]:jobs.append(copy(name,base,changes))
def build(n):
 p=subprocess.run([str(CLI),'build',str(R/'bots'/('eval1103_'+n)),'--release','--output',str(D/'builds'/('eval1103_'+n+'.wasm'))],capture_output=True,text=True);(D/'logs'/('build-'+n+'.log')).write_text(p.stdout+p.stderr)
 if p.returncode:raise RuntimeError(n+p.stderr[-1000:])
 row={'bot':'eval1103_'+n,'wasm_sha256':hashlib.sha256((D/'builds'/('eval1103_'+n+'.wasm')).read_bytes()).hexdigest(),'source':{str(p.relative_to(R/'bots'/('eval1103_'+n))):hashlib.sha256(p.read_bytes()).hexdigest() for p in (R/'bots'/('eval1103_'+n)/'src').rglob('*') if p.is_file()}}
 print(n,row['wasm_sha256'],flush=True);return row
with cf.ThreadPoolExecutor(max_workers=2) as e:rows=list(e.map(build,jobs))
(D/'extra-build-manifest.json').write_text(json.dumps(rows,indent=2))
