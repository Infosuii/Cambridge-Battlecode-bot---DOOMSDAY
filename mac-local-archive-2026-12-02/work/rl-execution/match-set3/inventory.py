from pathlib import Path
import zipfile,io,hashlib,json,collections
source=Path('/Users/rishik/Documents/Codex/match set 3');root=Path(__file__).resolve().parent;out=root/'unique';out.mkdir(exist_ok=True);records=[];unique={}
sha=lambda b:hashlib.sha256(b).hexdigest()
def visit(data,where,depth=0):
 assert depth<=2 and len(data)<50000000
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  if 'replay.repl26a' in z.namelist():
   b=z.read('replay.repl26a');h=sha(b);fuel=[n for n in z.namelist() if n.endswith('.fuel')];assert len(fuel)==1
   side='A' if fuel[0].startswith('team-a') else 'B';key=h+'-'+side
   row={'source':where,'archive_sha256':sha(data),'replay_sha256':h,'own_side':side,'replay_bytes':len(b),'version_header_hex':b[:14].hex(),'canonical':key+'.zip'};records.append(row)
   if key not in unique:
    (out/(key+'.zip')).write_bytes(data);unique[key]=row
  else:
   for n in z.namelist():
    assert n.endswith('.zip') and z.getinfo(n).file_size<50000000
    visit(z.read(n),where+'::'+n,depth+1)
for p in sorted(source.glob('*.zip')):visit(p.read_bytes(),p.name)
groups=collections.defaultdict(list)
for row in records:groups[row['replay_sha256']].append(row['source'])
d={'source_files':len(list(source.glob('*.zip'))),'replay_payloads':len(records),'unique_replay_side_pairs':len(unique),'unique_replay_hashes':len(groups),'records':records,'duplicate_sets':[{'replay_sha256':h,'sources':v} for h,v in groups.items() if len(v)>1],'identity_warning':'Different platform IDs can carry identical replay bytes. These are repeated trajectories, not independent evidence; cannot tell deterministic repeats from stale-download bug without metadata.'}
(root/'inventory.json').write_text(json.dumps(d,indent=2)+'\n');print(json.dumps({k:v for k,v in d.items() if k not in ['records','duplicate_sets']},indent=2));print('multiplicities',dict(collections.Counter(map(len,groups.values()))))
