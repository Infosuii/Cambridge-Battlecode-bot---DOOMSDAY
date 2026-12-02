import json
from pathlib import Path
import struct

import wasmtime

here = Path(__file__).resolve().parent
replay = here / 'control-logs/replay.repl26a'
assets = Path('/Users/rishik/Library/Caches/cambc/assets/4200af5a9f7c53b2a5df0213c96e204256f01c7e32461a2540fa22cb62a881a7/visualiser/assets')
engine = wasmtime.Engine()
module = wasmtime.Module.from_file(engine, str(assets / 'v3_0_0-DBS2ESWO.wasm'))
store = wasmtime.Store(engine)
store.set_wasi(wasmtime.WasiConfig())
link = wasmtime.Linker(engine)
link.define_wasi()
exports = link.instantiate(store, module).exports(store)
exports['_initialize'](store)
memory = exports['memory']

def call(name, *args):
    assert exports[name](store, *args) == 0, (name, args)

def alloc(size):
    return exports['Engine_Malloc'](store, size)

raw = replay.read_bytes()
ptr, out = alloc(len(raw)), alloc(32)
memory.write(store, raw, ptr)
call('Game_FromReplayFileBytes', ptr, len(raw), out)
game, = struct.unpack('<Q', memory.read(store, out, out + 8))
call('Game_Runner_SetCheckpointsEnabled', game, 1)
call('Game_Visualiser_Timeline_GetMain', game, out)
timeline, = struct.unpack('<Q', memory.read(store, out, out + 8))
size = exports['Game_Visualiser_TimelineSnapshotSize'](store)
assert size == 42840
snapshot = alloc(size)
call('Game_Visualiser_Timeline_Seek', game, timeline, 26710, 0)
rows = {}
for _ in range(50000):
    call('Game_Visualiser_ReadTimelineState', game, snapshot)
    data = memory.read(store, snapshot, snapshot + 196 + 16 * 420)
    def u(offset):
        return struct.unpack_from('<I', data, offset)[0]
    assert u(0) == 1 and u(4) == size and u(172) <= 16
    if u(24) == 11:
        break
    if u(8) >= 1066 and (u(60) == 6 or (u(72) == 1 and u(76) == 6)):
        carrier = next(196 + i * 420 for i in range(u(172)) if u(196 + i * 420 + 4) == 6)
        x, y, hp, max_hp = struct.unpack_from('<iiff', data, carrier + 16)
        scores = struct.unpack_from('<2Q', data, 32)
        key = u(56), u(104), u(24), u(68)
        rows[key] = dict(round=u(8), input=u(56), phase=u(24), kind=u(68), actor=u(76),
                         awaiting=bool(u(20)), current=u(60), scores=list(scores), position=[x,y],
                         health=hp, max_health=max_hp, gems=u(carrier+40))
    call('Game_Visualiser_Timeline_ReplayNext', game, 1)
else:
    raise RuntimeError('No end reached')
(here / 'stock-steps.json').write_text(json.dumps(list(rows.values()), indent=2) + '\n')
print(len(rows))
