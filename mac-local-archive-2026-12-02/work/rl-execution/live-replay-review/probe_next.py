from pathlib import Path
import wasmtime,zipfile,struct,json
p=Path('/Users/rishik/Library/Caches/cambc/assets/9f65143598792e290d1a92b3594a1692c68f9e9312a3dbd65f76b27cc9e37272/visualiser/assets/v2_0_0-hWOQ1R8f.wasm')
e=wasmtime.Engine();store=wasmtime.Store(e);store.set_wasi(wasmtime.WasiConfig());link=wasmtime.Linker(e);link.define_wasi();mod=wasmtime.Module.from_file(e,str(p));ins=link.instantiate(store,mod);x=ins.exports(store);x['_initialize'](store);mem=x['memory'];alloc=lambda n:x['Engine_Malloc'](store,n);out=alloc(256)
def call(n,*a):
 v=x[n](store,*a)
 if v!=0:raise ValueError((n,v))
def read(fmt,ptr):return struct.unpack(fmt,bytes(mem.read(store,ptr,ptr+struct.calcsize(fmt))))
f=next(Path('/Users/rishik/Documents/Codex').glob('match-*.zip'))
with zipfile.ZipFile(f) as z:b=z.read('replay.repl26a')
ptr=alloc(len(b));mem.write(store,b,ptr);call('Game_FromReplayFileBytes',ptr,len(b),out);handle=read('<Q',out)[0]
call('Game_Visualiser_Timeline_GetMain',handle,out);timeline=read('<Q',out)[0]
call('Game_Visualiser_Timeline_Info',handle,timeline,out,out+8,out+16);size=read('<I',out)[0];print({'timeline_size':size,'handle':handle})
sz=x['Game_Visualiser_TimelineSnapshotSize'](store);snap=alloc(sz);print('snapshot',sz)
for pos in [0,size-1,size]:
 try:
  call('Game_Visualiser_Timeline_Seek',handle,timeline,pos,0);call('Game_Visualiser_ReadTimelineState',handle,snap);print(pos,read('<8I2Q',snap))
 except Exception as ex:print(ex)
call('Game_Visualiser_Timeline_Seek',handle,timeline,10,0)
for k in range(4):
 call('Game_Visualiser_ReadTimelineState',handle,snap);print('next',k,read('<8I2Q',snap),read('<4I',snap+48));call('Game_Visualiser_Timeline_ReplayNext',handle,1)
