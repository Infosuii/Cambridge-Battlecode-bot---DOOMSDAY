from pathlib import Path
import wasmtime,zipfile,struct,json,hashlib,datetime
r=Path(__file__).resolve().parents[1];folder=Path('/Users/rishik/Documents/Codex/Match Set2');wp=Path('/Users/rishik/Library/Caches/cambc/assets/9f65143598792e290d1a92b3594a1692c68f9e9312a3dbd65f76b27cc9e37272/visualiser/assets/v2_0_0-hWOQ1R8f.wasm');engine=wasmtime.Engine();module=wasmtime.Module.from_file(engine,str(wp));rows=[]
for archive in sorted(folder.glob('*.zip')):
 with zipfile.ZipFile(archive) as z:b=z.read('replay.repl26a');side=next(n for n in z.namelist() if n.endswith('.fuel'))[5].upper()
 store=wasmtime.Store(engine);store.set_wasi(wasmtime.WasiConfig());link=wasmtime.Linker(engine);link.define_wasi();x=link.instantiate(store,module).exports(store);x['_initialize'](store);mem=x['memory'];out=x['Engine_Malloc'](store,256);ptr=x['Engine_Malloc'](store,len(b));mem.write(store,b,ptr)
 def call(n,*args):
  code=x[n](store,*args)
  if code:raise ValueError((n,code))
 def rd(fmt,p):return struct.unpack(fmt,bytes(mem.read(store,p,p+struct.calcsize(fmt))))
 call('Game_FromReplayFileBytes',ptr,len(b),out);g=rd('<Q',out)[0];call('Game_Runner_SetCheckpointsEnabled',g,1);call('Game_Visualiser_Timeline_GetMain',g,out);tl=rd('<Q',out)[0];call('Game_Visualiser_Timeline_Info',g,tl,out,out+8,out+16);size=rd('<I',out)[0];call('Game_Visualiser_Timeline_Seek',g,tl,size,0);sz=x['Game_Visualiser_TimelineSnapshotSize'](store);assert sz==42840;snap=x['Engine_Malloc'](store,sz);call('Game_Visualiser_ReadTimelineState',g,snap);header=rd('<8I2Q',snap);scores=list(header[8:10]);outcome=header[7];assert outcome in [1,2,3] and header[6]==11
 maps=[]
 for mp in (r/'mac-project/maps').glob('*.map26a'):
  mb=mp.read_bytes()
  if b[14:14+len(mb)]==mb:maps.append(mp.name)
 row=dict(file=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),group_time_prefix=archive.name[6:19],our_side=side,map=maps,round=header[2],outcome=outcome,our_score=scores['AB'.index(side)],enemy_score=scores[1-'AB'.index(side)],our_win=outcome=='AB'.index(side)+1);rows.append(row);print(json.dumps(row),flush=True)
# Standalone official statistics fills the tenth game; platform identity still
# not encoded in either file format. Own-side expectation is from user's export.
d=json.loads((r.parent.parent/'outputs/rl-execution/MATCH_SET2_CAMSTAT.json').read_text());fname=next(folder.glob('*.camstat')).name;teams={t['team']:int(t['submittedGems']) for t in d['teams']};mh=d['match']['mapHash'];manifest=json.loads((r.parent.parent/'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json').read_text());maps=[m['file'] for m in manifest['maps'] if m['sha256']==mh]
rows.append(dict(file=fname,sha256=hashlib.sha256((folder/fname).read_bytes()).hexdigest(),group_time_prefix=fname[6:19],our_side='B',our_side_source='Same-prefix group exports all teamB; needs operator confirmation for isolatedstatisticsfile',map=maps,round=d['match']['roundsStarted'],outcome=d['match']['outcome'],our_score=teams['teamB'],enemy_score=teams['teamA'],our_win=d['match']['outcome']=='teamB'))
report=dict(scope='Fast final-outcome summary,9official-engine replay decodes+1officialCAMSTATdecode; not full failure analysis',expected_version='v107 peruser; submissionversion notencoded',matches=rows)
(r.parent.parent/'outputs/rl-execution/MATCH_SET2_QUICK_SUMMARY.json').write_text(json.dumps(report,indent=2)+'\n')
