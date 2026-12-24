"""Stratified transfer audit for x3mf2; never use inactive maps as tests of table generalisation."""
from analyse import *
def names(bot):return set(re.findall(r'// ([^ :]+):',(R/'bots'/f'eval1103_{bot}'/'src/x1_mapfit.h').read_text()))
old=names('x3mf');new=names('x3mf2')-old
G=json.loads((D/'enriched-games.json').read_text());result={'legacy_fitted_maps':sorted(old),'new_fitted_maps':sorted(new),'tests':{}}
for label,a,b,opps,sets in [
 ('seed1-old-new-three-opponents','x3mf','x3mf2',['v92','v86h','x1bru'],['pool']),
 ('seed1-old-new-external','x3mf','x3mf2',['v86h','x1bru'],['pool']),
 ('seed2-old-new','x3mf_s2','x3mf2_s2',['v86h'],['pool']),
 ('opponent-seed2-old-new','x3mf','x3mf2',['v86h_s2'],['pool']),
 ('seed1-v92-new-external','v92','x3mf2',['v86h','x1bru'],['pool']),
 ('styled-v92-new','v92','x3mf2',['v86h'],['styled']),
 ('maze-v92-new','v92','x3mf2',['v86h'],['maze'])]:
 rows=[g for g in G if g['opponent'] in opps and g['set'] in sets]
 groups={'all':lambda g:True}
 if sets==['pool']:groups.update(new12=lambda g:g['map'] in new,legacy13=lambda g:g['map'] in old,unfitted61=lambda g:g['map'] not in new|old)
 result['tests'][label]={}
 for group,test in groups.items():
  aa=[g for g in rows if g['bot']==a and test(g)];bb=[g for g in rows if g['bot']==b and test(g)]
  if not aa or not bb:continue
  x=paired(aa,bb);x['base']=aggregate(aa);x['candidate']=aggregate(bb);result['tests'][label][group]=x
# Distinct seeds are robustness environments, not independent samples of identical deterministic games.
for name in ['seed1-old-new-external','seed2-old-new','opponent-seed2-old-new']:
 if name in result['tests']:
  for subset,row in result['tests'][name].items():print(name,subset,row['games'],'net',row['net_wins'],'margin',round(row['margin_delta'],1),'CI',row['winrate_delta_map_CI'])
write('overfit-analysis.json',result)
