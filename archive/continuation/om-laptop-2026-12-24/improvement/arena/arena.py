#!/usr/bin/env python3
"""Linux Battlecode improvement loop. Standard library; no paid API calls."""
import argparse, collections, contextlib, datetime as dt, fcntl, hashlib
import json, math, os, random, re, shutil, statistics, subprocess, time, sys
from pathlib import Path
from zoneinfo import ZoneInfo
from compact_reference import compact
from reporting import report, reporting, show_status
progress_report = report
BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
DATA.mkdir(exist_ok=True)
CFG = json.loads((BASE / 'config.json').read_text())
WORK = (BASE / CFG['workspace']).resolve()
CLI = (BASE / CFG['cli']).resolve()

def today():
    return dt.datetime.now(ZoneInfo('Europe/London')).date().isoformat()

def load(name, default=None):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default

def save(name, obj):
    p = DATA / name
    t = p.with_suffix(p.suffix + '.tmp')
    with t.open('w') as f:
        json.dump(obj, f, indent=2); f.flush(); os.fsync(f.fileno())
    t.replace(p)

def rows(name):
    p = DATA / name
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []

def record(name, obj):
    with (DATA / name).open('a') as f:
        f.write(json.dumps(obj) + '\n'); f.flush(); os.fsync(f.fileno())

def stopped():
    return (BASE / 'STOP').exists()

def pause(seconds):
    report(f'Waiting {seconds:.0f}s; next action at {(dt.datetime.now(ZoneInfo("Europe/London")) + dt.timedelta(seconds=seconds)):%H:%M:%S}')
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if stopped(): raise RuntimeError('STOP requested')
        time.sleep(min(1, max(0, end-time.monotonic())))

def cli(*args, mutate=False, as_json=True, restoring=False):
    if mutate and stopped() and not restoring: raise RuntimeError('STOP requested')
    report('Platform: ' + ' '.join(map(str, args[:2])))
    cmd = [str(CLI), *map(str, args)] + (['--json'] if as_json else [])
    # Never retry a mutation: a lost response may still mean the server accepted it.
    for attempt in range(1 if mutate else 3):
        if mutate: record('actions.jsonl', {'at':time.time(), 'intent':cmd[1:]})
        r = subprocess.run(cmd, cwd=WORK, text=True, capture_output=True, timeout=180)
        if r.returncode == 0:
            return json.loads(r.stdout) if as_json else r.stdout
        err = (r.stderr + r.stdout)[-1500:]
        if any(s in err.lower() for s in ('sign in first','not logged','session expired')):
            (DATA/'NEEDS_LOGIN').write_text(err)
            raise RuntimeError('Login needed: run cambc login')
        if mutate or attempt == 2: raise RuntimeError(err)
        report(f'Platform request failed; retry {attempt+2}/3: {err[:200]}')
        pause(5 * (attempt+1))

def live():
    d = cli('submissions','list')
    return d['active']['version'], d

def fingerprint(bot):
    h = hashlib.sha256()
    for p in sorted((Path(bot)/'src').rglob('*')):
        if p.is_file(): h.update(str(p.relative_to(bot)).encode()); h.update(p.read_bytes())
    return h.hexdigest()

def ladder():
    out=[]
    for p in range(1,20):
        d=cli('ladder','--limit',100,'--page',p); t=d.get('teams',[]); out+=t
        if len(t)<100: break
    save('ladder.json',out)
    return out

def fetch():
    report('Collecting ladder standings and recent match history')
    L=ladder(); ratings={t['teamId']:t.get('rating') for t in L}
    seen={g['id'] for g in rows('games.jsonl')}
    jobs=[]
    for team,kind,limit in [('me',k,CFG['own_limit']) for k in ('ranked','unranked','tournament')] + [(t['teamId'],'ranked',CFG['top_games']) for t in L[:CFG['top_teams']] if t['teamId']!=CFG['team']]:
        cursor=None
        for page in range(CFG['fetch_pages'] if team=='me' else 1):
            args=['matches','list','--team',team,'--kind',kind,'--limit',limit]
            if cursor: args+=['--cursor',cursor]
            d=cli(*args); ms=d.get('matches',[])
            jobs.extend(ms)
            cursor=d.get('nextCursor')
            if not cursor or not ms: break
    recent_groups=rows('groups.jsonl')[-6:]
    for group in reversed(recent_groups):
        if group.get('role')=='scout':jobs=cli('match-groups','show',group['group']).get('matches',[])+jobs
    replay_count=0
    added=0
    for m in jobs:
        mid=m['matchId']
        if mid in seen or m.get('status')!='finished': continue
        if stopped() or added>=CFG['max_new_per_cycle']: break
        report(f'Downloading match {added+1}/{CFG["max_new_per_cycle"]}: {m["kind"]} | {m["map"]} | {mid}')
        dest=DATA/'summaries'/f'{mid}.json'; dest.parent.mkdir(exist_ok=True)
        if not dest.exists(): cli('matches','summary',mid,'-o',dest,'--json',as_json=False)
        if sum(p.stat().st_size for p in DATA.rglob('*') if p.is_file())>CFG['disk_budget_gb']*1e9:break
        res=json.loads(dest.read_text())
        teams=[]
        for t in m['teams']:
            tm='teamA' if t['side']=='a' else 'teamB'
            teams.append(dict(id=t['teamId'],us=t['teamId']==CFG['team'], side=t['side'], result=t.get('result'),version=t.get('version'),rating=ratings.get(t['teamId']),s=compact(res,tm)))
        g=dict(id=mid,group=m.get('groupId'),at=m['createdAt'],kind=m['kind'],map=m['map'],rounds=res['match'].get('roundsCompleted'),teams=teams,own=any(t['us'] for t in teams),cli=CFG['expected_cli'],rating_provenance='ladder_at_fetch',raw=str(dest),engine=res['match'].get('engineVersion'),engine_hash=res['match'].get('engineBuildHash'))
        record('games.jsonl',g);seen.add(mid);added+=1
        # Keep a bounded raw replay sample; compact records and summaries remain useful without it.
        size=sum(p.stat().st_size for p in DATA.rglob('*') if p.is_file())
        if replay_count<CFG['replays_per_cycle'] and size<CFG['disk_budget_gb']*1e9:
            rp=DATA/'replays'/(mid+'.repl26a');rp.parent.mkdir(parents=True,exist_ok=True)
            cli('matches','download',mid,'-o',rp,as_json=False)
            replay_count+=1
    report(f'Collection complete: {added} new summaries, {replay_count} full replays; {len(seen)} total matches stored')
    return len(seen)

def pair(g):
    a=next((t for t in g['teams'] if t['us']),None)
    b=next((t for t in g['teams'] if not t['us']),None)
    return a,b

def features(g):
    a,b=pair(g)
    if not a or not b: return {}
    s,t=a['s'],b['s']; end=g.get('rounds') or 0
    f={}
    for rnd,idx in ((100,1),(300,3),(600,5)):
        if end>=rnd:
            for k in ('earned','collec','submit','deaths','monste','champi'):
                f[f'{k}@{rnd}']=s[k][idx]-t[k][idx]
    f['lost_proxy']=s['lost']-t['lost']
    f['camp_deaths']=s['camp']-t['camp']
    f['unbanked_proxy']=(s['collec'][-1]-s['submit'][-1])-(t['collec'][-1]-t['submit'][-1])
    return f

def analyse():
    progress_report('Analysing current-engine games and opponent bands')
    all_games=rows('games.jsonl')
    games=[g for g in all_games if g.get('engine')=='3.0.0' and g.get('own') and pair(g)[0].get('result') in ('win','loss')]
    bands=collections.defaultdict(list)
    for g in games:
        a,b=pair(g)
        if a.get('rating') is None or b.get('rating') is None: band='unknown'
        else:
            gap=b['rating']-a['rating'];band='stronger' if gap>=100 else 'weaker' if gap< -100 else 'peer'
        bands[band].append(g)
    report={'legacy_games_excluded':sum('engine' not in g for g in all_games),'engine':'3.0.0','games':len(games),'at':time.time(),'bands':{},'caveats':['Associations are hypotheses, not causal attribution.','Imported rating timestamps may be approximate.','Carried gems near death and collected-minus-banked are proxies, not exact waste.','Terminal timeline values are never treated as round-600 observations in short matches.']}
    lines=[f'# Battlecode improvement brief — {today()}',f'{len(games)} current-engine own decisive matches; {report["legacy_games_excluded"]} unversioned archive matches excluded.']
    for band,gs in bands.items():
        gs=sorted(gs,key=lambda g:g['at'])[-400:]
        train=gs[:int(len(gs)*.75)];valid=gs[int(len(gs)*.75):]
        effects=[]
        keys=sorted({k for g in train for k in features(g)})
        for k in keys:
            w=[features(g)[k] for g in train if k in features(g) and pair(g)[0]['result']=='win']
            l=[features(g)[k] for g in train if k in features(g) and pair(g)[0]['result']=='loss']
            if min(len(w),len(l))<8:continue
            scale=max(statistics.pstdev(w+l),1)
            effect=(statistics.mean(w)-statistics.mean(l))/scale
            vw=[features(g)[k] for g in valid if k in features(g) and pair(g)[0]['result']=='win']
            vl=[features(g)[k] for g in valid if k in features(g) and pair(g)[0]['result']=='loss']
            stable=min(len(vw),len(vl))>=4 and effect*(statistics.mean(vw)-statistics.mean(vl))>0
            effects.append(dict(feature=k,effect=round(effect,3),chronological_confirmation=stable,n=len(w)+len(l)))
        effects.sort(key=lambda x:-abs(x['effect']))
        wins=sum(pair(g)[0]['result']=='win' for g in gs)
        report['bands'][band]=dict(n=len(gs),wins=wins,effects=effects[:8])
        lines.append(f'\n## {band}: {wins}/{len(gs)} wins')
        lines.extend(f"- {e['feature']}: separation {e['effect']:+.2f} SD; later-data direction {'confirmed' if e['chronological_confirmation'] else 'unconfirmed'} (n={e['n']})." for e in effects[:4])
    history=rows('experiments.jsonl'); trust=collections.defaultdict(lambda:[1,1])
    for h in history:
        for cause in h.get('causes',[]):trust[cause][0 if h.get('promote') else 1]+=1
    report['experiment_trust']={k:a/(a+b) for k,(a,b) in trust.items()}
    lines+=['\n## Next experiment','Choose one mechanism supported by replay evidence; test it prospectively on a frozen panel.','Keep failures in experiments.jsonl; do not infer strength from training/local win rate.','\n'+ '\n'.join(report['caveats'])]
    save('analysis.json',report);(DATA/'brief.md').write_text('\n'.join(lines)+'\n')
    progress_report(f'Analysis complete: {len(games)} own decisive games; saved data/brief.md')
    return report

def gate(clusters, min_pairs=None):
    """Paired group-cluster bootstrap: do not treat five related games as independent."""
    n=sum(len(c) for c in clusters);k=len(clusters)
    if not n:return dict(promote=False,n=0,clusters=k,gain=0,lower=-1)
    gain=sum(map(sum,clusters))/n
    rng=random.Random(20261105);boot=[]
    for _ in range(4000):
        sample=rng.choices(clusters,k=k)
        boot.append(sum(map(sum,sample))/sum(map(len,sample)))
    boot.sort();lower=boot[int(CFG['alpha']*len(boot))]
    return dict(n=n,clusters=k,gain=gain,lower=lower,promote=n>=(min_pairs or CFG['min_pairs']) and k>=CFG['min_clusters'] and gain>=CFG['min_gain'] and lower>0)

def quota():
    q=cli('match-groups','quota')['quota']
    if q['limit']-q['used']<=CFG['quota_reserve']:raise RuntimeError('Quota reserve reached; retry next cycle')

def create_group(team,**opts):
    quota();args=['match-groups','create',team]
    for k,v in opts.items():args+=['--'+k.replace('_','-'),v]
    d=cli(*args,mutate=True);gid=d.get('groupId') or d.get('id')
    if not gid:raise RuntimeError('Missing group ID; inspect actions journal; do not retry blindly')
    return gid

def scout():
    history=[r for r in rows('scouting.jsonl') if r['day']==today()]
    if len(history)>=6:return
    version,_=live();L=load('ladder.json',[]) or ladder()
    me=next(t for t in L if t['teamId']==CFG['team'])
    panel=sorted((t for t in L if t['teamId']!=CFG['team']),key=lambda t:abs(t['rating']-me['rating']-100))[:12]
    if not panel:return
    team=panel[len(history)%len(panel)]['teamId']
    # Reserve the slot before sending: an uncertain response consumes the slot too.
    record('scouting.jsonl',dict(day=today(),team=team,version=version,status='intent'))
    gid=create_group(team,sides='a,b,a,b,a' if len(history)%2==0 else 'b,a,b,a,b')
    record('groups.jsonl',dict(role='scout',group=gid,version=version,team=team))
    print('Queued unranked scout group',gid)
    return gid

def collect(gid):
    for _ in range(180):
        d=cli('match-groups','show',gid);ms=d.get('matches',[])
        if len(ms)==5 and all(m.get('status')=='finished' for m in ms):return sorted(ms,key=lambda x:x['position'])
        if any(m.get('status') in ('failed','error','cancelled') for m in ms):raise RuntimeError('Group failed; experiment invalid')
        pause(10)
    raise RuntimeError('Group completion timeout')

def own(m):
    return next(t for t in m['teams'] if t['teamId']==CFG['team'])

def activate(v):
    cli('submissions','activate',v,mutate=True,as_json=False,restoring=True)
    for _ in range(60):
        if live()[0]==v:return
        # Restoration must work even when STOP is present.
        time.sleep(1)
    raise RuntimeError('Activation did not complete')

def recover():
    tx=load('transaction.json')
    if not tx or tx.get('complete'):return
    v,_=live()
    if tx.get('candidate_version') is None:
        raise RuntimeError('Uncertain upload: inspect submissions and reconcile transaction.json before resuming')
    if v==tx['candidate_version']:activate(tx['champion'])
    elif v!=tx['champion']:raise RuntimeError('Team changed live version; leaving teammate selection untouched')
    tx['complete']=True;tx['recovered']=True;save('transaction.json',tx)

def test_candidate(c):
    champ,info=live();
    if info.get('frozen') or info.get('compilationPaused'):raise RuntimeError('Platform submissions unavailable')
    bot=Path(c['bot']).resolve();sha=fingerprint(bot)
    if c.get('source_hash')!=sha:raise RuntimeError('Candidate hash changed; run local gate first')
    if not c.get('local_pass'):raise RuntimeError('Local gate required')
    if not c.get('engine')==CFG['expected_cli']:raise RuntimeError('Local and platform engine provenance mismatch')
    history=[h for h in rows('experiments.jsonl') if h.get('day')==today()]
    if len(history)>=CFG['max_tests_per_day'] or sum(h.get('promote',False) for h in history)>=CFG['max_promotions_per_day']:return
    L=ladder();me=next(t for t in L if t['teamId']==CFG['team'])
    panel=sorted([t for t in L if t['teamId']!=CFG['team']],key=lambda t:abs(t['rating']-me['rating']-100))[:12]
    if not panel:raise RuntimeError('No opponent panel')
    # Freeze champion groups before uploading; persist each accepted group immediately.
    base=[]
    for i in range(CFG['groups_per_test']):
        if live()[0]!=champ:raise RuntimeError('Teammate changed champion')
        gid=create_group(panel[i%len(panel)]['teamId'],sides='a,b,a,b,a' if i%2==0 else 'b,a,b,a,b')
        record('groups.jsonl',dict(role='baseline',group=gid,champion=champ))
        base.append((panel[i%len(panel)]['teamId'],gid,collect(gid)))
    tx=dict(champion=champ,candidate_hash=sha,candidate_version=None,complete=False)
    save('transaction.json',tx)
    if live()[0]!=champ:raise RuntimeError('Live version changed before upload')
    out=cli('submit',bot,'--note',c.get('name',bot.name)[:78],mutate=True,as_json=False)
    m=re.search(r'version\s+(\d+)',out,re.I)
    if not m:raise RuntimeError('Upload version ambiguous: manual reconciliation required')
    v=int(m[1]);tx['candidate_version']=v;save('transaction.json',tx)
    clusters=[];promote=False
    try:
        for _ in range(180):
            current,info=live()
            if current==v:break
            if current!=champ:raise RuntimeError('Teammate changed live version')
            entry=next((r for r in info.get('submissions',[]) if r['version']==v),{})
            if entry.get('status') in ('failed','error','rejected'):raise RuntimeError('Platform build failed')
            if entry.get('status') in ('ready','inactive'):
                activate(v)
                break
            pause(10)
        else:raise RuntimeError('Upload never became active')
        for team,gid,ms in base:
            if live()[0]!=v:raise RuntimeError('Candidate no longer active')
            maps=[m['map'] for m in ms];sides=[own(m)['side'] for m in ms]
            ng=create_group(team,source_group=gid,maps=','.join(maps),sides=','.join(sides))
            record('groups.jsonl',dict(role='candidate',group=ng,source=gid,version=v))
            ns=collect(ng);delta=[]
            for a,b in zip(ms,ns):
                if a['map']!=b['map'] or own(a)['side']!=own(b)['side']:raise RuntimeError('Pair provenance mismatch')
                ra,rb=own(a).get('result'),own(b).get('result')
                score={'win':1.,'loss':0.,'draw':.5,'tie':.5}
                if ra not in score or rb not in score:raise RuntimeError('Invalid result')
                delta.append(score[rb]-score[ra])
            clusters.append(delta)
        if live()[0]!=v:raise RuntimeError('Team changed selection at final decision')
        result=gate(clusters);promote=result['promote']
        record('experiments.jsonl',dict(result,day=today(),version=v,champion=champ,source_hash=sha,causes=c.get('causes',[])))
    finally:
        current,_=live()
        if current==v and not promote:activate(champ)
        elif current not in (v,champ) or (promote and current!=v):raise RuntimeError('Teammate changed live selection; transaction needs review')
        tx.update(complete=True,promoted=promote);save('transaction.json',tx)

def export_rl():
    """Critic dataset only. Summary metrics cannot reconstruct legal action observations."""
    report('Exporting RL critic data with separate map splits')
    out=DATA/'rl';out.mkdir(exist_ok=True);handles={k:(out/f'{k}.jsonl').open('w') for k in ('train','validation','test')}
    n=0
    try:
        for g in rows('games.jsonl'):
            if g.get('engine')!='3.0.0':continue
            a,b=pair(g)
            if not a or a.get('result') not in ('win','loss'):continue
            # All observations for a match group and map stay together; split by map.
            bucket=int(hashlib.sha256(str(g['map']).encode()).hexdigest(),16)%10
            split='test' if bucket==0 else 'validation' if bucket==1 else 'train'
            f=features(g)
            for rnd in (100,300,600):
                fs={k:v for k,v in f.items() if k.endswith('@'+str(rnd))}
                if not fs:continue
                handles[split].write(json.dumps(dict(match=g['id'],group=g.get('group'),map=g['map'],round=rnd,features=fs,target=float(a['result']=='win'),schema='summary-critic-v1',policy_eligible=False))+'\n');n+=1
    finally:
        for f in handles.values():f.close()
    save('rl/manifest.json',dict(rows=n,schema='summary-critic-v1',split='map hash 80/10/10',policy_training=False))
    report(f'RL export complete: {n} critic examples saved in data/rl')
    return n

def agent_budget():
    d=load('account-days.json',{});day=today();account=CFG['account_id']
    if day in d and d[day]['account']!=account:raise RuntimeError('One AI account per London calendar day')
    used=d.get(day,{}).get('sessions',0)
    if used>=1:raise RuntimeError('Daily AI session spent; continue local collection/testing')
    d[day]=dict(account=account,sessions=used+1);save('account-days.json',d)

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['doctor','import','analyse','fetch','rl-data','once','loop','recover','agent','scout']);p.add_argument('--source',type=Path);p.add_argument('--platform',action='store_true');a=p.parse_args()
    with (DATA/'runner.lock').open('w') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('Another runner owns the workspace')
        if a.command=='doctor':
            print(subprocess.check_output([CLI,'--version'],text=True).strip());print('workspace',WORK);print('source RL trainer',CFG['trainer_command'] or 'not configured');print('live',live()[0]);return
        if a.command=='import':
            seen={g['id'] for g in rows('games.jsonl')}
            for line in a.source.read_text().splitlines():
                g=json.loads(line)
                if g['id'] not in seen:record('games.jsonl',g);seen.add(g['id'])
            analyse();return
        if a.command=='analyse':analyse();return
        if a.command=='rl-data':print(export_rl());return
        if a.command=='recover':recover();return
        if a.command=='scout':scout();return
        if a.command=='agent':
            if not CFG['agent_command']:raise SystemExit('Use DAILY_PROMPT.md in your chosen AI session, or configure agent_command as an argv array')
            agent_budget();subprocess.run(CFG['agent_command'],cwd=WORK,check=True,timeout=3600);return
        cycle_number=0
        if stopped():report('STOP file is present; remove improvement/arena/STOP to run again')
        while not stopped():
            cycle_number+=1
            report(f'CYCLE {cycle_number} starting | {"platform tests enabled" if a.platform else "collection and analysis only"}')
            if a.platform:recover()
            version=subprocess.check_output([CLI,'--version'],text=True).strip()
            if version!='cambc '+CFG['expected_cli']:raise RuntimeError('CLI version changed: revalidate engine and candidates')
            fetch();analyse();export_rl()
            if a.platform:
                q=load('queue.json',[])
                if q:
                    test_candidate(q[0]);save('queue.json',q[1:])
                else:scout()
            report(f'CYCLE {cycle_number} complete')
            if a.command!='loop':break
            pause(CFG['cycle_seconds'])

if __name__=='__main__':
    if sys.argv[1:] == ['status']:
        show_status()
    else:
        try:
            with reporting('arena ' + (sys.argv[1] if len(sys.argv)>1 else 'help')):
                main()
        except (RuntimeError,subprocess.SubprocessError,KeyboardInterrupt) as e:
            print('Stopped:', e, flush=True)
            raise SystemExit(130 if isinstance(e,KeyboardInterrupt) else 1)
