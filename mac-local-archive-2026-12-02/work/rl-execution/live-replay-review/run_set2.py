from pathlib import Path
import subprocess,concurrent.futures as cf,json,time
r=Path(__file__).resolve().parents[1];folder=Path('/Users/rishik/Documents/Codex/Match Set2');jobs=[('88a',sorted(folder.glob('match-01a1a88a-*.zip'))),('893',sorted(folder.glob('match-01a1a893-*.zip')))];assert [len(v) for _,v in jobs]==[5,4]
start=time.monotonic()
def run(job):
 label,files=job;out=r.parent.parent/'outputs/rl-execution'/('MATCH_SET2_'+label+'_REPLAYS.json');log=r/'live-replay-review'/('set2_'+label+'.log')
 with open(log,'w') as f:p=subprocess.run([str(r/'.venv/bin/python'),str(r/'live-replay-review/analyze_uploaded.py'),'--archives',*map(str,files),'--out',str(out),'--version','v107 user-reported','--opponent','Pending group identity confirmation'],stdout=f,stderr=subprocess.STDOUT,timeout=1800)
 return dict(group=label,files=len(files),returncode=p.returncode,report=str(out),log=str(log))
with cf.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(run,jobs))
(r/'live-replay-review/set2_status.json').write_text(json.dumps(dict(stage='complete' if all(x['returncode']==0 for x in results) else 'failed',wall_seconds=time.monotonic()-start,results=results),indent=2)+'\n');assert all(x['returncode']==0 for x in results)
