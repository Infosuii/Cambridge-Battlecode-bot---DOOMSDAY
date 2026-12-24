"""Shared parts of the auto-improvement system: paths, platform CLI with retries, state, action log, stop switch."""
import json, os, subprocess, sys, time

AUTO = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(AUTO))
V4 = os.path.join(ROOT, "v4")
LAB = os.path.join(ROOT, "agent2", "lab")
DATA = os.path.join(AUTO, "data")
os.makedirs(DATA, exist_ok=True)
CAMBC = os.path.join(V4, "cambc.exe")
US = "fcf5f666"
STOP = os.path.join(AUTO, "STOP")
CFG = json.load(open(os.path.join(AUTO, "config.json")))


def asc(x):
    return str(x).encode("ascii", "replace").decode()


def log(msg):
    line = f"{time.strftime('%m-%d %H:%M:%S')} {asc(msg)}"
    print(line, flush=True)
    with open(os.path.join(DATA, "actions.log"), "a") as f:
        f.write(line + "\n")


def stopped():
    return os.path.exists(STOP)


class LoginExpired(Exception):
    pass


def cli(*a, tries=5):
    """cambc with retries on rate limits; raises LoginExpired if the session has ended."""
    r = None
    for k in range(tries):
        r = subprocess.run([CAMBC, *a], capture_output=True, encoding="utf-8", errors="replace", cwd=V4)
        err = (r.stderr or "") + (r.stdout or "")[:300]
        low = err.lower()
        if "login" in low and ("expired" in low or "not logged" in low or "log in" in low or "sign in" in low):
            raise LoginExpired(asc(err)[:200])
        if r.returncode == 0:
            return r
        if "429" in err or "rate" in low or "timed out" in low or "connection" in low:
            time.sleep(20 * (k + 1))
            continue
        time.sleep(3)
    return r


def cli_json(*a, tries=5):
    for k in range(tries):
        r = cli(*a, "--json", tries=tries)
        try:
            return json.loads(r.stdout)
        except Exception:
            time.sleep(15 * (k + 1))
    return None


def load(name, default):
    p = os.path.join(DATA, name)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return default


def save(name, obj):
    p = os.path.join(DATA, name)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, p)


def append_jsonl(name, rows):
    with open(os.path.join(DATA, name), "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


def read_jsonl(name):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for l in f:
            try:
                out.append(json.loads(l))
            except Exception:
                pass
    return out


def ladder():
    rows, page = [], 1
    while True:
        d = cli_json("ladder", "--limit", "100", "--page", str(page))
        if not d:
            break
        t = d.get("teams", [])
        rows += t
        if len(t) < 100:
            break
        page += 1
    return rows


def live_version():
    d = cli_json("submissions", "list")
    return (d or {}).get("active", {}).get("version"), d


def free_gb():
    o = subprocess.run(["powershell", "-NoProfile", "-c", "(Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB"], capture_output=True, text=True).stdout
    try:
        return float(o.strip().splitlines()[-1])
    except Exception:
        return 99.0


def py(*a, env=None):
    e = dict(os.environ, E95_JOBS=str(CFG["local_jobs"]))
    if env:
        e.update(env)
    return subprocess.run([sys.executable, "-P", *a], cwd=ROOT, env=e, capture_output=True, text=True)
