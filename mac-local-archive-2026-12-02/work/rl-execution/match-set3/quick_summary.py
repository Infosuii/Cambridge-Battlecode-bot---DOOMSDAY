from pathlib import Path
import wasmtime,zipfile,struct,json,hashlib,datetime
r=Path(__file__).resolve().parents[1];folder=r/'match-set3/unique';wp=Path('/Users/rishik/Library/Caches/cambc/assets/4200af5a9f7c53b2a5df0213c96e204256f01c7e32461a2540fa22cb62a881a7/visualiser/assets/v3_0_0-DBS2ESWO.wasm');engine=wasmtime.Engine();module=wasmtime.Module.from_file(engine,str(wp));rows=[]
for archive in sorted(folder.glob('*.zip')):
 with zipfile.ZipFile(archive) as z:b=z.read('replay.repl26a');side=next(n for n in z.namelist() if n.endswith('.fuel'))[5].upper()
 store=wasmtime.Store(engine);store.set_wasi(wasmtime.WasiConfig());link=wasmtime.Linker(engine);link.define_wasi();x=link.instantiate(store,module).exports(store);x['_initialize'](store);mem=x['memory'];out=x['Engine_Malloc'](store,256);ptr=x['Engine_Malloc'](store,len(b));mem.write(store,b,ptr)
 def call(n,*args):
  code=x[n](store,*args)
  if code:raise ValueError((n,code))
 def rd(fmt,p):return struct.unpack(fmt,bytes(mem.read(store,p,p+struct.calcsize(fmt))))
 call('Game_FromReplayFileBytes',ptr,len(b),out);g=rd('<Q',out)[0];call('Game_Runner_SetCheckpointsEnabled',g,1);call('Game_Visualiser_Timeline_GetMain',g,out);tl=rd('<Q',out)[0];call('Game_Visualiser_Timeline_Info',g,tl,out,out+8,out+16);size=rd('<I',out)[0];call('Game_Visualiser_Timeline_Seek',g,tl,size,0);sz=x['Game_Visualiser_TimelineSnapshotSize'](store);assert sz==42840;snap=x['Engine_Malloc'](store,sz);call('Game_Visualiser_ReadTimelineState',g,snap);header=rd('<8I2Q',snap);scores=list(header[8:10]);outcome=header[7];assert outcome in [1,2,3] and header[6]==11
 maps=[]
 for mp in (r/'current-runtime-project/maps').glob('*.map26a'):
  mb=mp.read_bytes()
  if b[14:14+len(mb)]==mb:maps.append(mp.name)
 row=dict(file=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),group_time_prefix=archive.name[6:19],our_side=side,map=maps,round=header[2],outcome=outcome,our_score=scores['AB'.index(side)],enemy_score=scores[1-'AB'.index(side)],our_win=outcome=='AB'.index(side)+1);rows.append(row);print(json.dumps(row),flush=True)

inventory=json.loads((r/'match-set3/inventory.json').read_text())
for row in rows:
 row['sources']=[x['source'] for x in inventory['records'] if x['canonical']==row['file']]
report=dict(scope='Offline final outcome decode of20unique supplied trajectories, no platform identity/version inference',unique_trajectories=len(rows),source_files=inventory['source_files'],payloads=inventory['replay_payloads'],version_label='v107 confirmed byuser; replay version3.0.0 is engineformat, not submission version',matches=rows)
(r.parent.parent/'outputs/rl-execution/MATCH_SET3_QUICK_SUMMARY.json').write_text(json.dumps(report,indent=2)+'\n')
