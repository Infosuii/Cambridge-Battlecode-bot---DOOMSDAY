"""Two training-map observable-global-state ABI probes, not strength evaluation."""
from pathlib import Path
import subprocess
import json
import hashlib
import numpy as np

root=Path(__file__).resolve().parents[1]
out=root/'runs/native-global-task-probe01';assert not out.exists();out.mkdir()
wasm=root/'native-global-task-shadow/probe.wasm'
cases=[]
for name,side in [('02fields.map26a','A'),('00reverse-spiral.map26a','B')]:
    p=out/(Path(name).stem+'-'+side)
    a=['--label','global-shadow','--language','cpp',str(wasm)]
    b=['--label','v92','--language','cpp',str(root/'mac-project/bots/jd-v92-mac/.cambc/build-release/bot-injected.wasm')]
    if side=='B':a,b=b,a
    cmd=[str(root/'.venv/bin/cambc'),'__run-match','--rounds','2000','--map',str(root/'mac-project/maps'/name),
         '--outdir',str(p),'--statistics',str(p.with_suffix('.json')),'--json','--fuel-quantum','100000','--log-limit','8388608',*a,'--',*b]
    proc=subprocess.run(cmd,capture_output=True,timeout=900);assert proc.returncode==0,proc.stderr
    stats=json.loads(p.with_suffix('.json').read_text())
    assert stats['diagnostics']['detailedCaptureComplete'] and not any(stats['diagnostics']['botFaults'].values())
    rows={};done={};last={}
    for line in (p/f'team-{side.lower()}.stdout').read_bytes().replace(b'\0',b'').splitlines():
        t=line.decode().split()
        if t[0]=='JGT1':
            assert len(t)==13
            logical,engine,body,seq,ref,crew,n,f0,f1=map(int,t[1:10])
            ids=np.frombuffer(bytes.fromhex(t[10]),dtype='<u2')
            valid=np.array([c=='1' for c in t[11]])
            x=np.frombuffer(bytes.fromhex(t[12]),dtype='<i2').reshape(n,48)
            assert logical==engine and 0<n<=64 and len(ids)==n and np.array_equal(ids,np.arange(n))
            assert seq==last.get(body,0)+1 and seq<=4
            assert len(t[11])==n and not set(t[11])-set('01')
            assert (x[:,31]==256).all() and (x[:,5:8].sum(1)==256).all()
            assert (x[valid,15]==256).all()
            assert (x[:,14]==256).sum()==int(ref>=0)
            if ref>=0:assert x[ref,14]==256
            assert f0>=f1
            last[body]=seq;rows[body,seq]=dict(round=engine,groups=n,valid=int(valid.sum()),feature_fuel=f0-f1,prelog_fuel=f1)
        elif t[0]=='JGE1':
            assert len(t)==5
            body,seq,rnd,fuel=map(int,t[1:]);assert (body,seq) not in done
            done[body,seq]=(rnd,fuel)
        else:raise ValueError('unexpected stdout '+t[0])
    assert rows and rows.keys()==done.keys()
    assert all(done[k][0]==v['round'] for k,v in rows.items())
    cases.append(dict(map=name,side=side,rows=len(rows),bodies=len(last),groups_per_row=sorted({v['groups'] for v in rows.values()}),
                      valid_groups_min=min(v['valid'] for v in rows.values()),valid_groups_max=max(v['valid'] for v in rows.values()),
                      feature_fuel_median=float(np.median([v['feature_fuel'] for v in rows.values()])),feature_fuel_max=max(v['feature_fuel'] for v in rows.values()),
                      feature_plus_log_fuel_median=float(np.median([v['feature_fuel']+v['prelog_fuel']-done[k][1] for k,v in rows.items()])),
                      minimum_marker_fuel=min(v[1] for v in done.values()),all_markers_same_round=True))
    print(cases[-1],flush=True)
report=dict(scope='Observable GLOBAL task feature interface only, no model/action/training/strength change',
            schema='jd-global-task-q8-v1',features_per_group=48,max_groups=64,probe_cap_per_body=4,
            wasm_sha256=hashlib.sha256(wasm.read_bytes()).hexdigest(),cases=cases,
            limitations=['Capped diagnostic rows are not complete on-policy training trajectories.',
                         'Logged state is remembered/observable, not omniscient map state.',
                         'Validity masks known path fields, not full combat/staffing eligibility. Existing executor safety must still apply.',
                         'No actual global task policy or learned team assignment yet.',
                         'Probe/logging consumes fuel and may change trajectories.','Maps with over64 groups are skipped.'])
(root.parent.parent/'outputs/rl-execution/GLOBAL_TASK_FEATURE_PROBE.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
