"""Fixed development benchmark against the user-provided 747942bb source archive."""
from pathlib import Path
import concurrent.futures as cf
import hashlib
import json
import subprocess
import time
import numpy as np

root=Path(__file__).resolve().parent
out=root/'runs/user-bot-747942bb-vs-v107'
assert not out.exists()
out.mkdir()
ours=root/'native_pointer_reference/upper5_greedy_deploy.wasm'
opponent=root/'user-bot-747942bb/opponent.wasm'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(ours)=='0b4a30f84e4a80bc73f099ed801ed79bd9cdd8ecdaa5af41d50bed6bfb0d389d'
manifest=json.loads((root.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text())
maps=[x for x in manifest['maps'] if x['split']=='development']
assert len(maps)==15
plan=dict(ours='exact v107 greedy upper5 release',ours_sha256=sha(ours),opponent_sha256=sha(opponent),
          source_archive_sha256='747942bb5904d2c2fa15d281f864a5db495d7113eab4624214fee2305ad446eb',
          maps=maps,sides=['A','B'],fuel_quantum=100000,round_cap=2000,
          scope='All15 established DEVELOPMENT maps/both sides, no reserved maps, no ladder operations')
(out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
def run(cell):
    m,side=cell
    assert sha(root/'mac-project/maps'/m['file'])==m['sha256']
    name=Path(m['file']).stem+'-'+side;p=out/name
    a=['--label','v107','--language','cpp',str(ours)]
    b=['--label','uploaded-747942bb','--language','cpp',str(opponent)]
    if side=='B':a,b=b,a
    cmd=[str(root/'.venv/bin/cambc'),'__run-match','--rounds','2000','--map',str(root/'mac-project/maps'/m['file']),
         '--outdir',str(p),'--statistics',str(p.with_suffix('.json')),'--json','--fuel-quantum','100000','--log-limit','0',*a,'--',*b]
    result=subprocess.run(cmd,capture_output=True,timeout=900)
    assert result.returncode==0,result.stderr[-1500:]
    d=json.loads(p.with_suffix('.json').read_text())
    assert d['diagnostics']['detailedCaptureComplete'] and not any(d['diagnostics']['botFaults'].values())
    assert d['match']['mapHash']==m['sha256']
    team='team'+side;other='teamB' if side=='A' else 'teamA'
    def fuel(t):return sum(len(e['entries']) for e in d['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==t)
    scores={t['team']:int(t['submittedGems']) for t in d['teams']}
    outcome=d['match']['outcome'];score=.5 if outcome=='draw' else float(outcome==team)
    row=dict(map=m['file'],family=m['family'],side=side,score=score,our_gems=scores[team],opponent_gems=scores[other],
             own_fuel_outs=fuel(team),opponent_fuel_outs=fuel(other),rounds=d['match']['roundsCompleted'],seed=d['match']['seed'],
             map_sha256=m['sha256'],statistics_sha256=sha(p.with_suffix('.json')))
    for f in p.iterdir():
        assert f.is_file();f.unlink()
    p.rmdir()
    print(json.dumps(row),flush=True)
    return row
started=time.monotonic()
with cf.ThreadPoolExecutor(max_workers=2) as pool:
    rows=list(pool.map(run,[(m,s) for m in maps for s in ['A','B']]))
assert sha(ours)==plan['ours_sha256'] and sha(opponent)==plan['opponent_sha256']
families=sorted({x['family'] for x in rows});rng=np.random.default_rng(110747)
groups=[np.array([x['score'] for x in rows if x['family']==f]) for f in families]
boot=[np.concatenate([groups[i] for i in rng.integers(len(groups),size=len(groups))]).mean() for _ in range(10000)]
report=dict(scope=plan['scope'],our_artifact=plan['ours'],artifacts=plan,games=len(rows),families=len(families),
            wins=sum(x['score']==1 for x in rows),losses=sum(x['score']==0 for x in rows),draws=sum(x['score']==.5 for x in rows),
            score_rate=float(np.mean([x['score'] for x in rows])),family_bootstrap_95=np.quantile(boot,[.025,.975]).tolist(),
            our_fuel_outs=sum(x['own_fuel_outs'] for x in rows),opponent_fuel_outs=sum(x['opponent_fuel_outs'] for x in rows),
            no_bot_faults=True,all_statistics_complete=True,wall_seconds=time.monotonic()-started,cells=rows,
            limitations=['Established development maps, not sealed confirmation or live ladder.',
                         'One deterministic game per map/side, not30 independent RNG repetitions.',
                         'Uploaded bot identity comes from user archive; no assumption it is Agent2 latest deployment.',
                         'Exact v107 is our tested candidate; this does not test hypothetical future training.'])
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
target=root.parent.parent/'outputs/rl-execution/UPLOADED_BOT_VS_V107.json'
target.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('cells','artifacts')},indent=2))
