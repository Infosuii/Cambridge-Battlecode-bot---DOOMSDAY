p = 'agent2/lab/nn_rl6.py'
s = open(p, encoding='utf-8').read()
a = 'A2_STACK=1 A2_CFG_S3=14377 A2_CFG_S4=12297 A2_CFG_S5=14377 CLFS=9".split()  # exactly nnm4\n'
assert s.count(a) == 1
s = s.replace(a, 'A2_STACK=1".split()  # exactly the champion: its setups come from NN_CFG\n_c = os.environ.get("NN_CFG", "14377,12297,14377,9").split(",")\nFLAGS += [f"A2_CFG_S3={_c[0]}", f"A2_CFG_S4={_c[1]}", f"A2_CFG_S5={_c[2]}", f"CLFS={_c[3]}"]\n')
a = 'TRAIN_MAPS = {s: [(s, f) for f in maplist(s)] for s, _ in MAPSETS}\nEVAL_OPP'
assert s.count(a) == 1
s = s.replace(a, '''TRAIN_MAPS = {s: [(s, f) for f in maplist(s)] for s, _ in MAPSETS}
_weak = {x for x in os.environ.get("NN_WEAK_MAPS", "").split(",") if x}
if _weak:  # the maps we lose on the platform come up three times as often
    TRAIN_MAPS["maps_pool86"] = TRAIN_MAPS["maps_pool86"] + [(s, f) for s, f in TRAIN_MAPS["maps_pool86"] if f[:-7] in _weak] * 2
EVAL_OPP''')
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('ok')
