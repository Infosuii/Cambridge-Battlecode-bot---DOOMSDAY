"""The RL version of the loop. Trains the network on the current champion's rules, weighted towards the maps the analysis says we lose, tests checkpoints locally with noise on both sides, and hands the best to the same paired platform test (data/queue.json). GPU and CPU only, no AI tokens. Pauses the platform loop's local games only by running when the loop sleeps: run it overnight or instead of the loop.
usage (project root): python -P agent2/auto/rl_cycle.py [--iters 10] [--games 600] [--top 2]"""
import json, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *

a = sys.argv[1:]
arg = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
ITERS, GAMES, TOP = arg("--iters", 10), arg("--games", 600), arg("--top", 2)
st = load("state.json", {})
gen = st.get("rl_gen", 0) + 1
wd = os.path.join(ROOT, "agent2", "auto", "data", f"rl{gen}")
init = st.get("rl_init", "agent2/nn_rl6/student_10.pt")
base = st.get("base") or dict(s3=14377, s4=12297, s5=14377, clfs=9)
rep = load("report.json", {})
weak = []
for b in ("far above", "above", "level"):
    weak += [m for m, _ in rep.get("bands", {}).get(b, {}).get("worst_maps", [])]
env = dict(NN_CFG=f"{base['s3']},{base['s4']},{base['s5']},{base.get('clfs', 9)}", NN_WEAK_MAPS=",".join(sorted(set(x.replace("_", "-") for x in weak))))
log(f"RL generation {gen}: from {init}, config {env['NN_CFG']}, boosted maps {env['NN_WEAK_MAPS'][:120]}")
r = py(os.path.join(LAB, "nn_rl6.py"), wd, init, str(ITERS), "--games", str(GAMES), "--eval-every", "2", env=env)
if r.returncode != 0:
    log("RL generation failed: " + asc(r.stdout + r.stderr)[-400:])
    sys.exit(1)
scores = []
for l in open(os.path.join(wd, "rl.log")):
    m = re.search(r"EVAL iter (\d+) .*score ([\d.]+)%", l)
    if m and int(m.group(1)) > 0:
        scores.append((float(m.group(2)), int(m.group(1))))
scores.sort(reverse=True)
q = load("queue.json", [])
for s, it in scores[:TOP]:
    wh = os.path.relpath(os.path.join(wd, f"student_w_{it}.h"), ROOT).replace("\\", "/")
    q.append(dict(name=f"aurl{gen}c{it}", weights=wh, s3=base["s3"], s4=base["s4"], s5=base["s5"], clfs=base.get("clfs", 9), causes=["farm_speed", "gold_engine"], label=f"RL generation {gen} round {it}, local {s}%"))
save("queue.json", q)
if scores:
    st = load("state.json", {})
    st["rl_gen"] = gen
    st["rl_init"] = os.path.relpath(os.path.join(wd, f"student_{scores[0][1]}.pt"), ROOT).replace("\\", "/")
    save("state.json", st)
log(f"RL generation {gen}: queued {[x for x in scores[:TOP]]} for the platform test")
