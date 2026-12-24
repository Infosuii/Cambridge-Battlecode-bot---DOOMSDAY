import json, re
p = 'agent2/auto/experiment.py'
s = open(p, encoding='utf-8').read()
a = '''    v = None
    for w in r.stdout.split():
        if w.isdigit():
            v = int(w)
            break
'''
assert s.count(a) == 1
s = s.replace(a, '''    m = re.search(r"version (\\d+)", r.stdout)
    v = int(m.group(1)) if m else None
''')
s = s.replace('import json, math, os, random, shutil, time\n', 'import json, math, os, random, re, shutil, time\n')
a = '''        if q and CFG["max_groups_per_hour"] - q["used"] >= n:
            return True
'''
assert s.count(a) == 1
s = s.replace(a, '''        if q and q["limit"] - q["used"] - CFG["quota_reserve"] >= n:
            return True
''')
i = s.index('def team_busy(d):')
j = s.index('def submit(c):')
s = s[:i] + '''def team_busy(d):
    """Someone uploaded or switched the team's bot recently: don't swap it under them. (statusAt also moves when games finish, so it can't tell us this.)"""
    now = time.time()
    st = load("state.json", {})
    live = (d or {}).get("active", {}).get("version")
    if live != st.get("live_seen"):
        st["live_seen"], st["live_seen_t"] = live, now
        save("state.json", st)
    rows = (d or {}).get("submissions", (d or {}).get("versions", []))
    newest = max((x.get("createdAt", "") for x in rows), default="")
    try:
        t_new = time.mktime(time.strptime(newest[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
    except Exception:
        t_new = 0
    ours = set(st.get("our_versions", []))
    mine = any(x.get("createdAt", "") == newest and x["version"] in ours for x in rows)
    q = CFG["quiet_minutes"] * 60
    return (not mine and now - t_new < q) or (live not in ours and now - st.get("live_seen_t", 0) < q and st.get("live_expected") != live)


''' + s[j:]
a = '''    log(f"submit {c['name']}: {asc(r.stdout).strip()[-120:]}")
'''
assert s.count(a) == 1
s = s.replace(a, a)
a = '''    v = int(m.group(1)) if m else None
'''
s = s.replace(a, a + '''    if v is not None:
        st = load("state.json", {})
        st["our_versions"] = st.get("our_versions", []) + [v]
        save("state.json", st)
''')
a = '''            st["our_status_at"] = d["active"]["statusAt"]
'''
assert s.count(a) == 1
s = s.replace(a, '''            st["live_expected"] = v
''')
open(p, 'w', encoding='utf-8', newline='\n').write(s)
c = json.load(open('agent2/auto/config.json'))
c.pop('max_groups_per_hour', None)
c['quota_reserve'] = 7
json.dump(c, open('agent2/auto/config.json', 'w'), indent=2)
q = [dict(name='nnm4', weights='agent2/student_i2m_w.h', s3=14377, s4=12297, s5=14377, clfs=9, causes=['gold_engine', 'farm_speed'], label='nnm4: nnfinal + fuel parts'),
     dict(name='nnrc10', weights='agent2/nn_rl6/student_w_10.h', s3=14377, s4=12297, s5=14377, clfs=9, causes=['gold_engine', 'farm_speed'], label='nnrc10: retrained network on nnm4')]
json.dump(q, open('agent2/auto/data/queue.json', 'w'))
print('ok')
