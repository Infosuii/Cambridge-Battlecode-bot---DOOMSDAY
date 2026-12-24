"""Immediate terminal progress, saved logs, and a 30-second process heartbeat."""
import contextlib
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parent / 'data'
_LOCK = threading.RLock()
_JOB = None
_PHASE = 'Starting'
_STARTED = None

def _write(message, state='running'):
    DATA.mkdir(exist_ok=True)
    now = dt.datetime.now(ZoneInfo('Europe/London'))
    line = f'[{now:%H:%M:%S}] {message}'
    print(line, flush=True)
    with (DATA / 'terminal.log').open('a') as f:
        f.write(line + '\n')
    if _JOB is not None:
        status = dict(pid=os.getpid(), job=_JOB, state=state, phase=_PHASE,
                      message=message, updated_at=now.isoformat(),
                      updated_epoch=time.time(), elapsed_seconds=round(time.monotonic()-_STARTED))
        path = DATA / f'status-{os.getpid()}.json'
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(status, indent=2))
        tmp.replace(path)

def report(message):
    global _PHASE
    with _LOCK:
        _PHASE = str(message)
        _write(_PHASE)

@contextlib.contextmanager
def reporting(job, interval=30):
    global _JOB, _STARTED, _PHASE
    _JOB, _STARTED = job, time.monotonic()
    stop = threading.Event()
    report(f'STARTED {job} | PID {os.getpid()} | heartbeat every {interval}s | Ctrl-C stops')
    def heartbeat():
        while not stop.wait(interval):
            with _LOCK:
                elapsed = int(time.monotonic()-_STARTED)
                _write(f'RUNNING {job} | {elapsed//60}m {elapsed%60}s elapsed | {_PHASE}')
    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        yield
    except BaseException as exc:
        with _LOCK:
            _PHASE = 'Stopped by user' if isinstance(exc, KeyboardInterrupt) else f'Failed: {exc}'
            _write(_PHASE, 'stopped' if isinstance(exc, KeyboardInterrupt) else 'failed')
        raise
    else:
        with _LOCK:
            _PHASE = 'Finished'
            _write(f'FINISHED {job}', 'finished')
    finally:
        stop.set()
        thread.join(timeout=1)
        _JOB = None

def show_status():
    paths = sorted(DATA.glob('status-*.json'), key=lambda p:p.stat().st_mtime, reverse=True)
    if not paths:
        print('No runs recorded yet. Start arena.py loop to see progress.', flush=True)
        return
    for path in paths[:8]:
        s = json.loads(path.read_text())
        age = max(0, int(time.time()-s['updated_epoch']))
        try:
            os.kill(s['pid'], 0)
            exists = True
        except ProcessLookupError:
            exists = False
        except PermissionError:
            exists = True
        state = s['state']
        if state == 'running':
            state = 'RUNNING' if exists and age < 65 else 'STALE / CHECK PROCESS' if exists else 'EXITED'
        print(f"{state.upper()} | PID {s['pid']} | {s['job']} | update {age}s ago | {s['phase']}", flush=True)

if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description='Run any command with terminal progress and a heartbeat.')
    p.add_argument('--label', default='task')
    p.add_argument('command', nargs=argparse.REMAINDER)
    args = p.parse_args()
    command = args.command
    if command[:1] == ['--']: command = command[1:]
    if not command: p.error('provide a command after --')
    try:
        with reporting(args.label):
            result = subprocess.run(command)
            if result.returncode: raise RuntimeError(f'Command exited with code {result.returncode}')
    except KeyboardInterrupt:
        sys.exit(130)
    except RuntimeError as exc:
        sys.exit(str(exc))
