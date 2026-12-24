from analyse import *
G=json.loads((D/'enriched-games.json').read_text());a=[];b=[]
for g in G:
 if g['set']!='pool':continue
 if g['bot'] in ['x3mf','x3mf2'] and g['opponent'] in ['v86h','x1bru','v86h_s2']:(a if g['bot']=='x3mf' else b).append(g)
 if g['bot'] in ['x3mf_s2','x3mf2_s2'] and g['opponent']=='v86h':
  x=dict(g,opponent='v86h:selfseed2');(a if g['bot']=='x3mf_s2' else b).append(x)
s=paired(a,b);write('robustness-panel.json',s);print({k:v for k,v in s.items() if k not in ['worst','best']})
