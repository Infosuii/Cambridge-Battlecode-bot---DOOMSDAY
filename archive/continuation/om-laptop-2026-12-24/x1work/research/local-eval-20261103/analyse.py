"""Paired analysis; resample whole maps, retaining all sides/opponents within map."""
import json,re,statistics as st,zipfile,io,csv,collections,hashlib
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2];D=R/'research/local-eval-20261103';RUNS=R/'research/dz/runs'
def write(n,x):(D/n).write_text(json.dumps(x,indent=2)+'\n')
def win(g):return g['outcome']=='team'+g['side']
def margin(g):return g['banked']-g['opponent_banked']
def load_summary(run,g,z=None):
 p=R/'artifacts/tmp/dz'/run/'games'/f"{g['map']}-{g['side']}"/'summary.json'
 if p.exists():return json.loads(p.read_text())
 return json.loads(z.read(f"games/{g['map']}-{g['side']}/summary.json"))
def ci_map(rows,key):
 by=collections.defaultdict(list)
 for g in rows:by[g['map']].append(key(g))
 a=np.array([st.mean(x) for x in by.values()]);rng=np.random.default_rng(1103)
 vals=a[rng.integers(0,len(a),(12000,len(a)))].mean(axis=1)
 return [float(x) for x in np.quantile(vals,[.025,.975])]
def aggregate(gs):
 def mean(k):return st.mean(g[k] for g in gs)
 out=dict(games=len(gs),wins=sum(win(g) for g in gs),winrate=sum(win(g) for g in gs)/len(gs),mean_margin=st.mean(margin(g) for g in gs),median_margin=st.median(margin(g) for g in gs),banked=mean('banked'),collected=mean('collected'),conversion=sum(g['banked'] for g in gs)/max(1,sum(g['collected'] for g in gs)),deaths=mean('deaths'),kills=mean('kills'),gold=mean('gold'),faults=sum(g['faults'] for g in gs),opponent_faults=sum(g['opponent_faults'] for g in gs),fuel_outs=sum(g['fuel_outs'] for g in gs),games_with_fuel_outs=sum(g['fuel_outs']>0 for g in gs),gem_loss=mean('gem_loss'),rounds=mean('rounds'),winrate_map_CI=ci_map(gs,lambda g:int(win(g))),margin_map_CI=ci_map(gs,margin))
 for key in ['fuel_early','fuel_pre400','fuel_post400','banks_pre400','bank_transactions','champion_damage']:
  out[key]=sum(g.get(key,0) for g in gs) if key.startswith('fuel_') else st.mean(g.get(key,0) for g in gs)
 vals=[g['first_bank'] for g in gs if g.get('first_bank') is not None]
 out['first_bank_mean']=st.mean(vals) if vals else None
 vals=[g['bank_size_mean'] for g in gs if g.get('bank_size_mean') is not None]
 out['bank_size_game_mean']=st.mean(vals) if vals else None
 for cp in ['250','500']:
  for m in ['banked','collected','deaths']:
   vals=[g['checkpoints'][cp][m] for g in gs if g['checkpoints'][cp][m] is not None and not g['checkpoints'][cp]['ended_before_checkpoint']]
   out[f'R{cp}_{m}']=st.mean(vals) if vals else None;out[f'R{cp}_n']=len(vals)
 return out
def paired(a,b):
 ka={(g['map'],g['side'],g['opponent'],g['set']):g for g in a};kb={(g['map'],g['side'],g['opponent'],g['set']):g for g in b};keys=sorted(ka.keys()&kb.keys());rows=[]
 for k in keys:
  x,y=ka[k],kb[k];rows.append(dict(map=k[0],win_delta=int(win(y))-int(win(x)),margin_delta=margin(y)-margin(x),banked_delta=y['banked']-x['banked'],deaths_delta=y['deaths']-x['deaths']))
 return dict(games=len(keys),gained=sum(g['win_delta']>0 for g in rows),lost=sum(g['win_delta']<0 for g in rows),net_wins=sum(g['win_delta'] for g in rows),winrate_delta=st.mean(g['win_delta'] for g in rows),winrate_delta_map_CI=ci_map(rows,lambda g:g['win_delta']),margin_delta=st.mean(g['margin_delta'] for g in rows),margin_delta_map_CI=ci_map(rows,lambda g:g['margin_delta']),banked_delta=st.mean(g['banked_delta'] for g in rows),deaths_delta=st.mean(g['deaths_delta'] for g in rows),worst=sorted(rows,key=lambda g:g['margin_delta'])[:10],best=sorted(rows,key=lambda g:g['margin_delta'])[-10:])
def main():
 cats={}; activations=[]
 for p in (R/'artifacts/tmp/dz/ce1103-earlybank_v99-v92-pool/games').glob('*/candidate.stdout'):
  matches=re.findall(r'PORTFOLIO category=(\d+) profile=(\d+) round=(\d+) cost=(\d+)',p.read_text())
  mp,side=p.parent.name.rsplit('-',1)
  if matches:cats[(mp,side)]='C'+str(int(matches[0][0])+1)
  activations.append(dict(map=mp,side=side,prints=len(matches),profiles=sorted(set(x[1] for x in matches)),rounds=sorted(set(int(x[2]) for x in matches)),max_cost=max([int(x[3]) for x in matches],default=None)))
 write('activation-bank.json',activations)
 allrows=[];runstats={}
 paths=list(RUNS.glob('ce1103-*/results.json'))+[RUNS/f'x1g-mf-g5070-pool-{opp}-01/results.json' for opp in ['v92','v86h','x1bru']]
 for p in paths:
  run=p.parent.name
  if run.startswith('ce1103-'):bot,opp,maps=run[len('ce1103-'):].rsplit('-',2)
  else:bot='x3mf';opp=run.split('-')[-2];maps='pool'
  data=json.loads(p.read_text());z=None
  if not (R/'artifacts/tmp/dz'/run/'games').exists():z=zipfile.ZipFile(p.parent/'evidence.zip')
  gs=[]
  for g0 in data['per_game']:
   g=dict(g0,bot=bot,opponent=opp,set=maps,run=run);s=load_summary(run,g,z);me='team'+g['side'];cs=[c for c in s['champions'] if c['team']==me]
   g.update(kills=sum(int(c['metrics']['kills']) for c in cs),gem_loss=sum(float(e['value']) for ev in s['events'] if ev['kind']=='gemLoss' and ev['owner'].get('team')==me for e in ev['entries'] if e['context']=='champion'),draft=[x['champion'] for x in s['roster']['draft'] if x['team']==me],category=cats.get((g['map'],g['side']),'unknown'),engine_hash=s['match']['engineBuildHash'])
   fuel_events=[x for e in s['events'] if e['kind']=='fuelExhausted' and e['owner'].get('team')==me for x in e['entries']]
   banks=[x for e in s['events'] if e['kind']=='gemSubmission' and e['owner'].get('team')==me for x in e['entries']]
   g.update(fuel_early=sum(x['timestamp']['round']<=10 for x in fuel_events),fuel_pre400=sum(10<x['timestamp']['round']<400 for x in fuel_events),fuel_post400=sum(x['timestamp']['round']>=400 for x in fuel_events),first_bank=min([x['timestamp']['round'] for x in banks],default=None),banks_pre400=sum(x['timestamp']['round']<400 for x in banks),bank_transactions=len(banks),bank_size_mean=st.mean(float(x['value']) for x in banks) if banks else None,champion_damage=sum(float(c['metrics']['championDamageDone']) for c in cs))
   gs.append(g)
  if z:z.close()
  allrows.extend(gs);runstats[run]=dict(aggregate(gs),fuel_mean=data['fuel_mean'],fuel_p99=data['fuel_p99'])
 write('enriched-games.json',allrows);write('run-summary.json',runstats)
 summaries={};pairs={}
 for panel,opps,maps in [('external',['v86h','x1bru'],'pool'),('screen',['v92'],'pool'),('styled',['v86h'],'styled'),('maze',['v86h'],'maze'),('oppseed2',['v86h_s2'],'pool')]:
  rows=[g for g in allrows if g['opponent'] in opps and g['set']==maps];bots=sorted(set(g['bot'] for g in rows))
  summaries[panel]={bot:aggregate([g for g in rows if g['bot']==bot]) for bot in bots}
  for base in ['v92','x3mf','x3mf2','v92_s2','x3mf_s2']:
   a=[g for g in rows if g['bot']==base]
   if not a:continue
   for bot in bots:
    if bot==base:continue
    b=[g for g in rows if g['bot']==bot];pairs[f'{panel}:{base}->{bot}']=paired(a,b)
 write('panel-summary.json',summaries);write('paired-summary.json',pairs)
 write('category-summary.json',{f'{bot}:{cat}':aggregate(gs) for (bot,cat),gs in group([g for g in allrows if g['set']=='pool' and g['opponent'] in ['v86h','x1bru']],lambda g:(g['bot'],g['category'])).items()})
 write('side-summary.json',{f'{bot}:{side}':aggregate(gs) for (bot,side),gs in group([g for g in allrows if g['set']=='pool' and g['opponent'] in ['v86h','x1bru']],lambda g:(g['bot'],g['side'])).items()})
 with (D/'run-summary.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=['run']+list(next(iter(runstats.values())).keys()));w.writeheader()
  for run,row in runstats.items():w.writerow(dict(run=run,**row))
 print(json.dumps({k:{b:(s['wins'],s['games'],round(s['mean_margin'],1)) for b,s in v.items()} for k,v in summaries.items()},indent=2))
def group(gs,key):
 d=collections.defaultdict(list)
 for g in gs:d[key(g)].append(g)
 return d
if __name__=='__main__':main()
