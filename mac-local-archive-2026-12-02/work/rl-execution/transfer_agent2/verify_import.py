"""Import pinned Agent2 weights using their native layout, never CL1 fields."""
import hashlib
import json
import os
from pathlib import Path
import torch

os.environ['NN_LAYOUT'] = '2'
os.environ['NN_STUDENT'] = '16x64'
import vendor_nn_model as M

root = Path(__file__).resolve().parent
path = root / 'student_i2m.pt'
raw = path.read_bytes()
assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == '9db47c99cebb92f83475e39954dd86294a9f69f0'
assert hashlib.sha256(raw).hexdigest() == '05052b6e8ddeb8eaa4cef760b8b24dda9cfee794207b0a2d12d7b06bfae9e5ec'
state = torch.load(path, weights_only=True, map_location='cpu')
assert all(isinstance(v, torch.Tensor) and v.dtype == torch.float32 and torch.isfinite(v).all() for v in state.values())
assert all((v > 0).all() for k, v in state.items() if k.startswith('prep.sd_'))
net = M.student(M.Prep())
net.load_state_dict(state, strict=True)
net.eval()
torch.set_num_threads(2)
# Synthetic ABI smoke only: no claim about actual game strength or fresh RL.
x = torch.zeros(2, M.NFEAT, dtype=torch.int16)
x[:, M.BLK['c'][0]] = 1
x[:, M.BLK['e'][0]] = 1
x[:, M.BLK['s'][0]] = torch.tensor([0, 12], dtype=torch.int16)
out = net(x)
assert all(torch.isfinite(v).all() for v in out.values())
torch.nn.functional.cross_entropy(out['target'], torch.tensor([0, 10])).backward()
assert all(torch.isfinite(p.grad).all() for p in net.parameters() if p.grad is not None)
report = dict(status='PRETRAINED_NATIVE_IMPORT_VERIFIED',
              source_commit='ecb0b9cdb170f3ff19f940fa702c899cb29c20ac',
              source_path='research/agent2-neural/models/student_i2m.pt',
              source_blob='9db47c99cebb92f83475e39954dd86294a9f69f0',
              sha256=hashlib.sha256(raw).hexdigest(), tensors=len(state),
              values=sum(v.numel() for v in state.values()), parameters=sum(p.numel() for p in net.parameters()),
              layout=M.LAYOUT, features=M.NFEAT, strict_load=True,
              synthetic_forward=True, finite_gradients=True,
              heads={k:list(v.shape) for k,v in out.items()},
              limits=['Synthetic import smoke only; no game evaluation or fresh RL training.',
                      'Agent2 layout2 is incompatible with CL1. Native encoder/collector integration required.'])
(root / 'import_manifest.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
