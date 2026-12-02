"""Build a candidate split without reading any match outcomes. Geometry audit is still required."""
import hashlib, json, re
from pathlib import Path
root = Path(__file__).resolve().parent
maps = root / 'mac-project/maps'
out = root.parent.parent / 'outputs/rl-execution/EVALUATION_MAP_MANIFEST.json'
groups = {
 'scarcity': ['starvation','ultrastarvation','famine','one-gem'],
 'arenas': ['arena','elk-arena','colosseum','showdown'],
 'monoliths': ['monolith','homonoliths'],
 'ambush': ['ambush','ambush-field'],
 'fracture': ['fracture','fragment'],
}
exposed = {'corners','oasis','crater','ambush','dunes'}
rows=[]
for p in sorted(maps.glob('*.map26a')):
 stem = re.sub(r'^\d+', '', p.stem)
 family = re.sub(r'-v\d+$','',stem)
 if family.startswith('adgato-gemcombat'): family='adgato-gemcombat'
 for name, members in groups.items():
  if stem in members: family=name
 rows.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
              'bytes':p.stat().st_size,'family':family,'previously_exposed':stem in exposed})
# Keep exact binary duplicates in the same family; fail on ambiguous groups rather than split them.
by_hash={}
for row in rows: by_hash.setdefault(row['sha256'],[]).append(row)
for same in by_hash.values():
 f=min(r['family'] for r in same)
 for r in same: r['family']=f
dev={r['family'] for r in rows if r['previously_exposed']}
families=sorted({r['family'] for r in rows}-dev,
 key=lambda f:hashlib.sha256(('jd-eval-family-v1:'+f).encode()).hexdigest())
confirm=set(families[:20]); dev.update(families[20:28])
for row in rows: row['split']='development' if row['family'] in dev else 'confirmation_reserved' if row['family'] in confirm else 'training'
manifest={
 'schema':'jd-eval-map-candidate-v1','status':'PROVISIONAL_REQUIRES_GEOMETRY_AUDIT',
 'pool':'local cambc SDK maps; source authority must be pinned in the final runner',
 'selection':'stable SHA256 family order; prior exposed maps forced to development; no match results used',
 'family_method':'conservative name groups plus exact-file duplicates; NOT a certified topology clustering',
 'holdout_claim':'reserved from our future tuning only; Agent2/pretraining exposure unknown',
 'seal_requirements':[
  'R1 extracts official-engine dimensions, symmetry, terrain/camp/altar/spawn geometry without using match outcomes',
  'Group rotated/reflected/near-duplicate geometry and variants together; resolve cross-split families',
  'Audit prior own training/evaluation exposure; move any exposed confirmation family to development',
  'Check size/topology/resource coverage in each split before any confirmation result is viewed',
  'Publish final manifest hash before candidate selection; reject map hash mismatches',
  'Record first confirmation access; revealed outcomes cannot guide hyperparameter tuning',
 ],
 'runtime':{'fuel_per_turn':100000,'sides':['A','B'],'independent_policy_seeds':[110401,110402,110403],
  'deterministic_repeats':'one result per identical deterministic setup; seeds must affect actual policy/game RNG'},
 'maps':rows,
 'counts':{s:{'maps':sum(r['split']==s for r in rows),'families':len({r['family'] for r in rows if r['split']==s})} for s in ['training','development','confirmation_reserved']}
}
out.write_text(json.dumps(manifest,indent=2)+'\n')
assert len(rows)==86 and len({r['file'] for r in rows})==86
assert all(len({r['split'] for r in rows if r['family']==f})==1 for f in {r['family'] for r in rows})
assert all(r['split']=='development' for r in rows if r['previously_exposed'])
assert all(len({r['split'] for r in v})==1 for v in by_hash.values())
print(json.dumps({'path':str(out),'counts':manifest['counts'],'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}))
