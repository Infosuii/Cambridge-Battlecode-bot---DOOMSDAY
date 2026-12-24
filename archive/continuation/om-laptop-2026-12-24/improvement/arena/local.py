"""Build and measure a fresh candidate with paired release games on explicit development maps."""
import argparse,json,subprocess,time
from pathlib import Path
import arena as A

def run(candidate,reference,maps,out,smoke=False):
    A.report(f'Local evaluation: {candidate.name} versus {reference.name}; {len(maps)*2} games')
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    cli_version=subprocess.check_output([A.CLI,'--version'],text=True).strip()
    if cli_version!='cambc '+A.CFG['expected_cli']:raise RuntimeError('CLI version mismatch')
    source_hash=A.fingerprint(candidate)
    built=[]
    for label,bot in [('candidate',candidate),('reference',reference)]:
        A.report(f'Building {label}: {bot.name}')
        target=out/(label+'.wasm')
        subprocess.run([A.CLI,'build',str(bot),'--release','--output',str(target)],cwd=A.WORK,check=True,timeout=600,stdout=subprocess.DEVNULL)
        built.append(target)
    if A.fingerprint(candidate)!=source_hash:raise RuntimeError('Source changed during build')
    games=[];faults=0;fuel=0
    for mp in maps:
        for side in ('a','b'):
            A.report(f'Playing game {len(games)+1}/{len(maps)*2}: {mp.stem}, candidate side {side.upper()}')
            dest=out/(mp.stem+'-'+side);dest.mkdir();stat=dest/'summary.json'
            bots=built if side=='a' else built[::-1]
            with (dest/'run.log').open('w') as log:
                subprocess.run([A.CLI,'run',*map(str,bots),'--map',str(mp),'--release','--fuel','100000','--json','--statistics',str(stat),'--out-dir',str(dest)],cwd=A.WORK,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
            d=json.loads(stat.read_text());m=d['match']
            if m['engineVersion']!='3.0.0':raise RuntimeError('Engine mismatch')
            team='teamA' if side=='a' else 'teamB'
            # Native faults are runtime defects, separate from strategy losses.
            faults+=sum(len(e.get('entries',[])) for e in d.get('events',[]) if e.get('kind')=='botFault' and e.get('owner',{}).get('team')==team)
            fuel+=sum(len(e.get('entries',[])) for e in d.get('events',[]) if e.get('kind')=='fuelExhausted' and e.get('owner',{}).get('team')==team)
            score=.5 if m['outcome'] in ('draw','tie') else float(m['outcome']==team)
            games.append(dict(map=mp.stem,side=side,score=score,engine=m['engineBuildHash']))
            A.report(f'Game {len(games)} complete: score {score:g}; running score {sum(g["score"] for g in games):g}/{len(games)}')
    if A.fingerprint(candidate)!=source_hash:raise RuntimeError('Source changed during evaluation')
    wins=sum(g['score'] for g in games);n=len(games)
    result=dict(bot=str(candidate),name=candidate.name,source_hash=source_hash,engine=A.CFG['expected_cli'],local_pass=not smoke and n>=40 and wins/n>=.44 and faults==0,games=n,wins=wins,faults=faults,fuel_exhaustions=fuel,smoke=smoke,cells=games)
    (out/'result.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='cells'},indent=2))
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--maps',type=Path,nargs='+',required=True);p.add_argument('--out',required=True);p.add_argument('--smoke',action='store_true');p.add_argument('--enqueue',action='store_true');a=p.parse_args()
    with A.reporting('local bot evaluation'):
        r=run(a.candidate.resolve(),a.reference.resolve(),[p.resolve() for p in a.maps],a.out,a.smoke)
    if a.enqueue and r['local_pass']:
        q=A.load('queue.json',[]);q.append(r);A.save('queue.json',q)
