from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from statistics import median
from zipfile import ZipFile

here = Path(__file__).resolve().parent
race = here.parent
root = race.parent
raw = race / 'v111-recall-screen'
plan = json.loads((raw / 'plan.json').read_text())
horizon = 500
maps = {m['file']:m for m in plan['maps']}

@lru_cache
def home_groups(map_name):
    archive = root / 'runs/map-audit/v3' / Path(map_name).with_suffix('.repl26a').name
    with ZipFile(archive) as z:
        log = z.read('team-a.stdout').replace(b'\0',b'').decode()
        map_bytes = (root/'current-runtime-project/maps'/map_name).read_bytes()
        replay_bytes = z.read('replay.repl26a')
        assert replay_bytes[14:14+len(map_bytes)] == map_bytes
    assert hashlib.sha256(map_bytes).hexdigest() == maps[map_name]['sha256']
    lines = log.splitlines()
    _, w, h, _ = next(x for x in lines if x.startswith('JDMAP ')).split()
    w,h = int(w),int(h)
    tiles = bytes.fromhex(next(x for x in lines if x.startswith('JDTILES ')).split()[1])
    assert len(tiles)==w*h
    spawn = {team:[(i%w,i//w) for i,v in enumerate(tiles) if v&flag]
             for team,flag in (('teamA',16),('teamB',32))}
    groups=[]
    for line in (s.split() for s in lines if s.startswith('JDGROUP ')):
        gold, gems, respawn = map(int,line[1:4])
        points = [tuple(map(int,p.split(',')))[:2] for p in line[4:]]
        near={t:min(max(abs(x-sx),abs(y-sy)) for x,y in points for sx,sy in starts) for t,starts in spawn.items()}
        home = min(near,key=near.get)
        if abs(near['teamA']-near['teamB']) < 4:
            home=None
        groups.append(dict(home=home,distances=near,gems=gems,gold=gold,respawn=respawn))
    return groups

def events(path,map_info):
    d=json.loads(path.read_text())
    m=d['match']
    assert d['diagnostics']['detailedCaptureComplete'] and not any(d['diagnostics']['botFaults'].values())
    assert m['mapHash']==map_info['sha256'] and m['engineBuildHash']==plan['engine']
    if m['roundsCompleted'] < horizon:
        return None
    clears=defaultdict(list)
    payouts=defaultdict(set)
    collection_value=defaultdict(int)
    for e in d['events']:
        if e['kind'] not in ('campClear','gemCollection'):
            continue
        for a in e['entries']:
            g=a['target']
            if isinstance(g,dict) and g['kind']=='campGroup' and a['timestamp']['round']<=horizon:
                assert 0<=g['id']<len(home_groups(map_info['file']))
                stamp=a['timestamp']
                record=(stamp['ordinal'],stamp['round'],e['owner']['team'])
                if e['kind']=='campClear':
                    clears[g['id']].append(record)
                else:
                    payouts[g['id']].add(record)
                    collection_value[g['id'],e['owner']['team']]+=int(a['value'])
    return m,{g:sorted(rows) for g,rows in clears.items()},{g:sorted(rows) for g,rows in payouts.items()},collection_value

def audit():
    results=[]
    absent=[]
    for m in plan['maps']:
        for opp in plan['opponents']:
            files=[raw/f"{Path(m['file']).stem}-{opp}-{s}.json" for s in ('A','B')]
            if not all(p.exists() for p in files):
                absent.append([m['file'],opp,'raw pair pending'])
                continue
            variants=[events(p,m) for p in files]
            if None in variants:
                absent.append([m['file'],opp,'game ended before fixed horizon'])
                continue
            assert variants[0][0]['seed']==variants[1][0]['seed']
            for group,info in enumerate(home_groups(m['file'])):
                home=info['home']
                if home is None: continue
                arm=int(home=='teamB')
                runs=[variants[i][1].get(group,[]) for i in (arm,1-arm)]
                own_clear=[[r for _,r,t in records if t==home] for records in runs]
                payout_delays=[]
                for i,seq in zip((arm,1-arm),runs,strict=True):
                    if len(seq)<2 or any(t!=home for _,_,t in seq):
                        payout_delays.append(None)
                        continue
                    payout=next((round_no for ordinal,round_no,t in variants[i][2].get(group,[])
                                 if seq[0][0] < ordinal < seq[1][0] and t==home),None)
                    payout_delays.append(None if payout is None else payout-seq[0][1])
                results.append(dict(map=m['file'],family=m['family'],opponent=opp,group=group,home=home,
                                    map_group=info,home_clears_v111=own_clear[0],home_clears_opponent=own_clear[1],
                                    first_clear_teams=[r[0][2] if r else None for r in runs],
                                    first_clear_to_payout_delay_v111_and_opponent=payout_delays,
                                    both_clear_sequences_home_only=all(all(t==home for _,_,t in seq) for seq in runs)))
    return results,absent

def summarize(rows):
    matched_first=[r for r in rows if r['home_clears_v111'] and r['home_clears_opponent']]
    contested=sum(any(t is not None and t!=r['home'] for t in r['first_clear_teams']) for r in rows)
    repeat=[r for r in matched_first if r['both_clear_sequences_home_only'] and
            min(len(r['home_clears_v111']),len(r['home_clears_opponent']))>=2]
    diffs=[r['home_clears_v111'][0]-r['home_clears_opponent'][0] for r in matched_first]
    repeat_diffs=[(r['home_clears_v111'][1]-r['home_clears_v111'][0])-
                  (r['home_clears_opponent'][1]-r['home_clears_opponent'][0]) for r in repeat]
    split=[(r,a-b) for r in repeat for a,b in [r['first_clear_to_payout_delay_v111_and_opponent']]
           if a is not None and b is not None]
    after_payout=[(r['home_clears_v111'][1]-r['home_clears_v111'][0])-
                  (r['home_clears_opponent'][1]-r['home_clears_opponent'][0])-delay for r,delay in split]
    return dict(physical_groups=len(rows),matched_first_groups=len(diffs),
                matched_repeat_groups_with_payout=len(split),
                clear_to_payout_delay_median_delta=median([v for _,v in split]) if split else None,
                payout_to_next_clear_delay_median_delta=median(after_payout) if split else None,
                matched_first_median_v111_minus_opponent=median(diffs) if diffs else None,
                v111_only_cleared=sum(bool(r['home_clears_v111']) and not r['home_clears_opponent'] for r in rows),
                opponent_only_cleared=sum(bool(r['home_clears_opponent']) and not r['home_clears_v111'] for r in rows),
                away_team_first_clears_in_either_arm=contested,matched_uncontested_repeat_groups=len(repeat_diffs),
                first_repeat_interval_median_v111_minus_opponent=median(repeat_diffs) if repeat_diffs else None)

def territories():
    rows=[]
    for m in plan['maps']:
        for opp in plan['opponents']:
            for side,other in [('A','B'),('B','A')]:
                p=raw/f"{Path(m['file']).stem}-{opp}-{side}.json"
                if not p.exists():
                    continue
                data=events(p,m)
                if data is None:
                    continue
                match,_,_,values=data
                ours,theirs='team'+side,'team'+other
                gap={k:0 for k in ('home','mid','away')}
                for (group,team),gems in values.items():
                    if team not in (ours,theirs):
                        continue
                    home=home_groups(m['file'])[group]['home']
                    key='mid' if home is None else 'home' if home==team else 'away'
                    gap[key]+=gems if team==ours else -gems
                rows.append(dict(map=m['file'],opponent=opp,side=side,outcome=match['outcome'],
                                 win=match['outcome']==ours,gap=gap))
    return rows

results,absent=audit()
summary={opp:summarize([r for r in results if r['opponent']==opp]) for opp in plan['opponents']}
maps_complete={m:summarize([r for r in results if r['map']==m]) for m in maps if any(r['map']==m for r in results)}
report=dict(scope='Stock v111 cross-side replay screen. Compare each physical camp group with the same team spawn when occupied by v111 or its opponent. Fixed horizon R500.',
            rule='Home is nearest spawn in Chebyshev distance with a four-tile margin. First clear by home team is observed or censored. Compare the first repeat interval only when both arms have at least two clears and all observed clears were by the home team.',
            limits='Spawn distance is a geometric proxy, and a paired repeat is conditional on both teams repeating by R500. Camp clears are game outcomes and can reflect pathing, damage, combat, gold, or time spent on other camps.',
            plan=plan,summary=summary,by_map=maps_complete,excluded_pairs=absent,groups=results)
territory=territories()
report['territory_by_round500']=territory
report['territory_gap_medians']={key:{region:median([r['gap'][region] for r in territory if r['win']==win])
                                     for region in ('home','mid','away')}
                               for key,win in [('wins',True),('other_results',False)]}
replays=[json.loads(line) for line in (raw/'games.jsonl').read_text().splitlines()]
loops=[dict(map=r['map'],opponent=r['opponent'],side=r['side'],run=group,
            win_now_score_possible=any(x['own_score']+x['gems']>=1000 for x in group))
       for r in replays for group in r['loops']]
report['recall_scan_snapshot']=dict(completed_decodes=len(replays),planned_decodes=plan['games'],loops=loops,
    interpretation='A loop below 1000 banked-plus-carried cannot satisfy v111’s win-now predicate.')
report['home_distance_margin_sensitivity']={}
for threshold in (4,6,8):
    selected=[r for r in results if abs(r['map_group']['distances']['teamA']-r['map_group']['distances']['teamB'])>=threshold]
    report['home_distance_margin_sensitivity'][threshold]=dict(overall=summarize(selected),
        by_map={m:summarize([r for r in selected if r['map']==m]) for m in maps})
report['limits'] += ' The clear-to-payout interval uses the next same-team native camp gem-collection event, including zero-gem awards. Payout-to-next-clear includes respawn, travel and killing time.'
out=root.parents[1]/'outputs/rl-execution/V111_CAMP_CYCLE_TIMING.json'
out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(dict(summary=summary,by_map=maps_complete,excluded_pairs=absent,territory_gap_medians=report['territory_gap_medians'],territory_cells=len(territory))))
