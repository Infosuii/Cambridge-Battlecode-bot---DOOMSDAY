from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

here=Path(__file__).resolve().parent
project=here.parents[1]
engine='96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'
guest=project/'mac-project/bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(guest)=='b260ebe4ecb2a8df4de229f60e980b41160a57726741cf72a653fc377a687343'
items=[json.loads(p.read_text()) for p in sorted((here/'maps').glob('*.json'))]
assert len(items)==22

def check(m):
    path=here/'maps'/(m['name']+'.map26a')
    assert sha(path)==m['sha256']
    with TemporaryDirectory(dir=here) as tmp:
        p=Path(tmp)
        run=subprocess.run([str(project/'runtime-v5/cambc'),'__run-match','--rounds','2000',
            '--map',str(path),'--outdir',str(p/'game'),'--statistics',str(p/'stat.json'),
            '--json','--fuel-quantum','100000','--log-limit','0',
            '--label','reference','--language','cpp',str(guest),
            '--','--label','reference','--language','cpp',str(guest)],
            cwd=project/'current-runtime-project',capture_output=True,text=True,timeout=180)
        if run.returncode:
            return m|dict(status='runner_failed',exit_code=run.returncode,reason=run.stderr[-500:])
        d=json.loads((p/'stat.json').read_text())
    match=d['match']
    assert match['mapHash']==m['sha256'] and match['engineBuildHash']==engine
    slots={t:sum(r['team']==t for r in d['roster']['draft']) for t in ('teamA','teamB')}
    faults=d['diagnostics']['botFaults']
    terminal=match['outcome'] in ('teamA','teamB','draw')
    valid=terminal and not any(faults.values()) and d['diagnostics']['detailedCaptureComplete'] and set(slots.values())=={m['team']}
    return m|dict(status='compatible' if valid else 'invalid',rounds=match['roundsStarted'],
        terminal=terminal,draft_slots_by_team=slots,faults=faults)

with ThreadPoolExecutor(max_workers=2) as pool:
    rows=list(pool.map(check,items))
out=project.parents[1]/'outputs/rl-execution/V111_GENERATED_PANEL_PREFLIGHT.json'
out.write_text(json.dumps(dict(scope='Compatibility only, frozen v92 mirror at normal Engine 3 fuel. Candidate matches and mirror scores are excluded.',
  source_ref='f584c0ad16ceafea0f6f69a8c2d91a9bb502707a',engine=engine,fuel_quantum=100000,reference_sha256=sha(guest),
  selection='22 generated maps whose primary template is outside the nine recent development templates. Cluster by primary template.',
  limits='Map donors and groups may overlap other templates. Prior team-wide exposure has not been established. Supplemental panel only.',
  maps=rows),indent=2)+'\n')
print([(r['name'],r['status']) for r in rows if r['status']!='compatible'])
print(sum(r['status']=='compatible' for r in rows),'compatible',len({r['template'] for r in rows if r['status']=='compatible'}),'families')
