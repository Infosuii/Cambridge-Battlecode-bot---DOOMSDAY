"""Offline replay analysis using the bundled official v2 engine and snapshot ABI.
No website access, opponent code or counterfactual causality claim.
"""
from pathlib import Path
import wasmtime,zipfile,struct,json,hashlib,collections,time,argparse,gzip
ap=argparse.ArgumentParser();ap.add_argument("--archives",type=Path,nargs="+",required=True);ap.add_argument("--out",type=Path,required=True);ap.add_argument("--version",required=True);ap.add_argument("--opponent",required=True);args=ap.parse_args()
assert not args.out.exists() and len({p.resolve() for p in args.archives})==len(args.archives)
r=Path(__file__).resolve().parents[1];assets=Path('/Users/rishik/Library/Caches/cambc/assets/4200af5a9f7c53b2a5df0213c96e204256f01c7e32461a2540fa22cb62a881a7/visualiser/assets');wasm=assets/'v3_0_0-DBS2ESWO.wasm'
engine=wasmtime.Engine();mod=wasmtime.Module.from_file(engine,str(wasm));reports=[];start=time.monotonic()
for archive in sorted(args.archives):
 with zipfile.ZipFile(archive) as z:
  assert z.getinfo('replay.repl26a').file_size<50000000
  b=z.read('replay.repl26a');fuelname=next(n for n in z.namelist() if n.endswith('.fuel'));our=0 if fuelname.startswith('team-a') else 1;fuel=z.read(fuelname)
 assert b[:8]==b'a62per\0\0' and b[8:14]==bytes([3,0,0,0,0,3]);assert len(fuel)>=77 and (len(fuel)-77)%8==0
 values=list(struct.unpack('<'+'Q'*((len(fuel)-77)//8),fuel[77:]));limits=[list(struct.unpack('<4Q',fuel[o:o+32])) for o in [13,45]]
 store=wasmtime.Store(engine);store.set_wasi(wasmtime.WasiConfig());link=wasmtime.Linker(engine);link.define_wasi();x=link.instantiate(store,mod).exports(store);x['_initialize'](store);mem=x['memory'];alloc=lambda n:x['Engine_Malloc'](store,n);out=alloc(256)
 def call(n,*a):
  code=x[n](store,*a)
  if code!=0:raise ValueError((n,code))
 def rd(fmt,ptr):return struct.unpack(fmt,bytes(mem.read(store,ptr,ptr+struct.calcsize(fmt))))
 ptr=alloc(len(b));mem.write(store,b,ptr);call('Game_FromReplayFileBytes',ptr,len(b),out);game=rd('<Q',out)[0];call('Game_Visualiser_Timeline_GetMain',game,out);tl=rd('<Q',out)[0];call('Game_Visualiser_Timeline_Info',game,tl,out,out+8,out+16);size=rd('<I',out)[0]
 sz=x['Game_Visualiser_TimelineSnapshotSize'](store);assert sz==42840;snap=alloc(sz)
 previous={};deaths=[];submissions=[];rollovers=collections.Counter();errors=collections.Counter();scorecurve=[];seen=set();prevscores=(0,0);last_round=-1
 frames=[]
 last_input=-1
 for pos in range(size*100+1):
  if pos==0:call('Game_Visualiser_Timeline_Seek',game,tl,0,0)
  else:call('Game_Visualiser_Timeline_ReplayNext',game,1)
  call('Game_Visualiser_ReadTimelineState',game,snap)
  data=bytes(mem.read(store,snap,snap+196+16*420));u=lambda o:struct.unpack_from('<I',data,o)[0];i=lambda o:struct.unpack_from('<i',data,o)[0]
  assert u(0)==1 and u(4)==42840 and last_input<=u(56)<=size;last_input=u(56);rnd=u(8);scores=struct.unpack_from('<2Q',data,32);count=u(172);assert count<=16
  champs={}
  for j in range(count):
   o=196+j*420;idx=u(o+4);c=dict(id=idx,team=u(o+8),type=u(o+12),x=i(o+16),y=i(o+20),alive=bool(u(o+32)),gold=u(o+36),gems=u(o+40),kills=u(o+44));champs[idx]=c
   old=previous.get(idx)
   if old and old['alive'] and not c['alive']:deaths.append(dict(round=rnd,**old,observation='last recorded carried gems immediately before alive-to-dead transition'))
  for team in range(2):
   if scores[team]>prevscores[team]:submissions.append(dict(round=rnd,team=team,amount=scores[team]-prevscores[team]))
  kind=u(68);actor=u(76);substep=u(104);key=(kind,u(100),u(96),actor,substep)
  if key not in seen and substep==0:
   if kind==26:rollovers[champs.get(actor,previous.get(actor,{})).get('team',-1)]+=1
   if kind==27:errors[champs.get(actor,previous.get(actor,{})).get('team',-1)]+=1
   seen.add(key)
  if rnd!=last_round:
   scorecurve.append(dict(round=rnd,scores=list(scores)))
   frames.append([rnd,*[[c['id'],c['team'],c['x'],c['y'],c['gems']] for c in champs.values() if c['alive']]])
   last_round=rnd
  previous=champs;prevscores=scores
  if u(56)==size and u(24)==11:break
 else:raise ValueError("replay did not terminate within bounded steps")
 final=dict(round=rnd,outcome=u(28),scores=list(scores),champions=list(champs.values()));assert final['outcome'] in [1,2,3]
 matches=[]
 for mp in (r/'current-runtime-project/maps').glob('*.map26a'):
  mb=mp.read_bytes()
  if b[14:14+len(mb)]==mb:matches.append(mp.name)
 rep=dict(archive=archive.name,archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),replay_sha256=hashlib.sha256(b).hexdigest(),our_side='AB'[our],map_exact_matches=matches,timeline_inputs=size,decoded_steps=pos+1,final=final,our_win=final['outcome']==our+1,own_fuel_records=len(values),own_fuel_consumed_quantiles={str(q):sorted(values)[min(len(values)-1,int((len(values)-1)*q))] for q in [0,.5,.9,.99,1]},fuel_limits=limits,own_records_over_100k=sum(v>100000 for v in values),fuel_rollover_steps_by_team=dict(rollovers),bot_error_steps_by_team=dict(errors),deaths_by_team=[sum(d['team']==t for d in deaths) for t in range(2)],last_predeath_carried_gems_by_team=[sum(d['gems'] for d in deaths if d['team']==t) for t in range(2)],deaths=deaths,submissions=submissions,score_curve=scorecurve)
 with gzip.open(args.out.parent / (rep['replay_sha256'] + '.positions.json.gz'), 'wt') as fp:
  json.dump({'replay_sha256': rep['replay_sha256'], 'map': matches, 'frames': frames}, fp, separators=(',', ':'))
 reports.append(rep);print(json.dumps({k:rep[k] for k in ['archive','our_side','map_exact_matches','our_win','deaths_by_team','last_predeath_carried_gems_by_team','fuel_rollover_steps_by_team']}),flush=True)
report=dict(scope='User-provided live replays decoded OFFLINE through official bundled engine; descriptive only',expected_version=args.version,opponent=args.opponent,identity_source='User-provided labels; replay files do not encode platform submission version or team name',engine_wasm_sha256=hashlib.sha256(wasm.read_bytes()).hexdigest(),snapshot_abi=42840,matches=reports,wall_seconds=time.monotonic()-start,limitations=['Replay-derived last-predeath carry is observational; not proof that changing a retreat rule improves outcome.','Fuel records above100k include draft/first-turn budgets; use explicit rollover steps for exhaustion counts.','Opponent team name/build not present in these replay files; do not label as Agent2 or a specific team without group metadata.','Deduplicated user batch, opponent labels pending; no broad ladder win-rate inference.'])
args.out.write_text(json.dumps(report,indent=2)+'\n')
