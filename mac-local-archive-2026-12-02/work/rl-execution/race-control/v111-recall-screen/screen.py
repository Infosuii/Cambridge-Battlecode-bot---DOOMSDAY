import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import subprocess

import wasmtime

here = Path(__file__).resolve().parent
race = here.parent
project = race.parent
runtime = project / 'current-runtime-project'
assets = Path('/Users/rishik/Library/Caches/cambc/assets/4200af5a9f7c53b2a5df0213c96e204256f01c7e32461a2540fa22cb62a881a7/visualiser/assets')
engine = wasmtime.Engine()
module = wasmtime.Module.from_file(engine, str(assets / 'v3_0_0-DBS2ESWO.wasm'))
engine_hash = '96ce858f548c14560eff737967a691a30eaf0a469afd1f4f400f125e094bd1fd'
stock = race / 'stock-v111-import/bots/submission/.cambc/build-release/bot-injected.wasm'
opponents = {
    'cpg': race / 'cpg-reference/cpg.wasm',
    'nnfinal': race / 'nnfinal/nnfinal.wasm',
    'v86h': race / 'strong-benchmarks/v86h/bots/submission/.cambc/build-release/bot-injected.wasm',
    'x3inv': race / 'strong-benchmarks/x3inv/bots/submission/.cambc/build-release/bot-injected.wasm',
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def scan(replay, side, final_input):
    store = wasmtime.Store(engine)
    store.set_wasi(wasmtime.WasiConfig())
    linker = wasmtime.Linker(engine)
    linker.define_wasi()
    api = linker.instantiate(store, module).exports(store)
    api['_initialize'](store)
    mem = api['memory']

    def call(name, *args):
        assert api[name](store, *args) == 0, (name, args)

    def alloc(size):
        return api['Engine_Malloc'](store, size)

    raw = replay.read_bytes()
    ptr, out = alloc(len(raw)), alloc(32)
    mem.write(store, raw, ptr)
    call('Game_FromReplayFileBytes', ptr, len(raw), out)
    game, = struct.unpack('<Q', mem.read(store, out, out + 8))
    call('Game_Visualiser_Timeline_GetMain', game, out)
    timeline, = struct.unpack('<Q', mem.read(store, out, out + 8))
    size = api['Game_Visualiser_TimelineSnapshotSize'](store)
    assert size == 42840
    snap = alloc(size)
    call('Game_Visualiser_Timeline_Seek', game, timeline, 0, 0)
    own = int(side == 'B')
    cancelled = {}
    seen = set()
    loops = []
    for _ in range(final_input * 100 + 1):
        call('Game_Visualiser_ReadTimelineState', game, snap)
        header = struct.unpack('<30I', mem.read(store, snap, snap + 120))
        kind, actor_kind, actor = header[17:20]
        if header[6] == 11:
            assert header[14] == final_input
            break
        if header[6] == 10 and actor_kind == 1 and kind in (11,16):
            turn, inp = header[2], header[14]
            key = actor, turn, inp, kind
            if key not in seen:
                seen.add(key)
                data = mem.read(store, snap + 172, snap + 196 + 16 * 420)
                count, = struct.unpack_from('<I', data)
                assert count <= 16
                for i in range(count):
                    base = 24 + i * 420
                    _, champion, team, _, x, y, hp, max_hp, alive, _, gems = struct.unpack_from('<4I2i2f3I', data, base)
                    if champion == actor and team == own and alive:
                        if kind == 16:
                            cancelled[actor, turn] = inp, x, y, gems
                        else:
                            prev = cancelled.pop((actor, turn), None)
                            if prev and prev[1:] == (x, y, gems) and gems >= 30:
                                scores = struct.unpack_from('<2Q', mem.read(store, snap + 32, snap + 48))
                                loops.append(dict(actor=actor, round=turn, cancel_input=prev[0], recall_input=inp,
                                                  position=[x,y], gems=gems, own_score=scores[own], hp=hp, max_hp=max_hp))
                        break
        call('Game_Visualiser_Timeline_ReplayNext', game, 1)
    else:
        raise RuntimeError('Replay did not finish')
    runs = []
    last = {}
    for row in loops:
        actor = row['actor']
        current = last.get(actor)
        if current and current[-1]['round'] + 1 == row['round'] and current[-1]['position'] == row['position']:
            current.append(row)
        else:
            last[actor] = [row]
            runs.append(last[actor])
    return [group for group in runs if len(group) >= 3]

def run(cell):
    map_info, opp, side = cell
    name = f"{Path(map_info['file']).stem}-{opp}-{side}"
    out = here / name
    stats = out.with_suffix('.json')
    args = [
        str(project / 'runtime-v5/cambc'), '__run-match', '--rounds', '2000', '--map',
        str(runtime / 'maps' / map_info['file']), '--outdir', str(out), '--statistics', str(stats),
        '--json', '--fuel-quantum', '100000', '--log-limit', '0'
    ]
    guests = [['--label', 'candidate', '--language', 'cpp', str(stock)],
              ['--label', opp, '--language', 'cpp', str(opponents[opp])]]
    if side == 'B':
        guests.reverse()
    subprocess.run([*args, *guests[0], '--', *guests[1]], cwd=runtime, check=True,
                   capture_output=True, timeout=180)
    result = json.loads(stats.read_text())
    m = result['match']
    assert m['engineBuildHash'] == engine_hash and m['mapHash'] == map_info['sha256']
    assert result['diagnostics']['detailedCaptureComplete'] and not any(result['diagnostics']['botFaults'].values())
    replay = out / 'replay.repl26a'
    loops = scan(replay, side, m['finalInput'])
    return dict(map=map_info['file'], family=map_info['family'], opponent=opp, side=side,
                seed=m['seed'], outcome=m['outcome'], replay_sha256=sha(replay), loops=loops)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--positive-control', action='store_true')
    args = parser.parse_args()
    if args.positive_control:
        root = race / 'v111-bank-trace/control-logs'
        data = json.loads(root.with_suffix('.json').read_text())
        loops = scan(root / 'replay.repl26a', 'B', data['match']['finalInput'])
        assert any(len(run) == 15 and run[0]['round'] == 1154 for run in loops)
        print('Positive control detects all 15 rounds')
        raise SystemExit(0)
    source = json.loads((race/'v111-cpg-diagnosis/plan.json').read_text())
    families = {}
    for m in source['maps']:
        if m['family'] != 'monoliths':
            families.setdefault(m['family'], m)
    maps = list(families.values())[::3]
    cells = [(m, opp, side) for m in maps for opp in opponents for side in ('A', 'B')]
    plan = dict(maps=maps, opponents={opp:sha(path) for opp,path in opponents.items()},
                stock=sha(stock), engine=engine_hash, fuel=100000, games=len(cells))
    (here / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    with (here / 'games.jsonl').open('x') as stream, ThreadPoolExecutor(max_workers=3) as pool:
        for i, row in enumerate(pool.map(run, cells), 1):
            stream.write(json.dumps(row)+'\n')
            stream.flush()
            print(i, len(cells), row['opponent'], row['map'], row['side'], len(row['loops']), flush=True)
