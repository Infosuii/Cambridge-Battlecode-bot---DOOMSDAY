"""Past-data-only state-value baseline; never deployed in the Battlecode actor."""
from pathlib import Path
import hashlib,json,numpy as np,torch
from torch import nn
r=Path(__file__).resolve().parents[1];here=Path(__file__).parent;out=here/'value01';assert not out.exists();torch.set_num_threads(2);torch.manual_seed(110411)
folders=[here/'real_batch_u0']+[r/'runs/native-query-continuation-01'/('cycle'+str(i))/'data' for i in range(1,5)]
features=[];targets=[];families=[];games=[];sources=[];game_id=0
for folder in folders:
 meta=json.loads((folder/'manifest.json').read_text());assert meta['schema']=='jd-native-query-command-v2'
 assert hashlib.sha256((folder/'data.npz').read_bytes()).hexdigest()==meta['data_sha256']
 with np.load(folder/'data.npz',allow_pickle=False) as z:h=z['h1'];g=z['game']
 for i,e in enumerate(meta['episodes']):
  assert e['status']=='terminated' and e['complete_command_producer']
  ix=np.flatnonzero(g==i);assert len(ix)==e['rows']
  if len(ix):
   # Equal32 states/game selected by time index, not outcomes. Duplicated
   # quantile positions on very short games retain equal game weighting.
   chosen=ix[np.linspace(0,len(ix)-1,32).astype(int)]
   features.append(h[chosen].astype(np.float32)/256);targets.extend([e['outcome']]*32);families.extend([e['family']]*32);games.extend([game_id]*32)
  game_id+=1
 sources.append(dict(manifest_sha256=hashlib.sha256((folder/'manifest.json').read_bytes()).hexdigest(),games=len(meta['episodes'])))
x=torch.from_numpy(np.concatenate(features));y=torch.tensor(targets,dtype=torch.float32);families=np.array(families);games=np.array(games)
allfam=sorted(set(families),key=lambda f:hashlib.sha256(('jd-value-family-v1:'+f).encode()).hexdigest());assert len(allfam)==40
validfam=set(allfam[:8]);val=np.array([f in validfam for f in families]);tr=~val
mean=x[tr].mean(0);std=x[tr].std(0).clamp_min(.1);xx=((x-mean)/std).clamp(-5,5)
model=nn.Sequential(nn.Linear(64,64),nn.ReLU(),nn.Linear(64,1),nn.Tanh());opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0001)
trainidx=torch.from_numpy(np.flatnonzero(tr));generator=torch.Generator().manual_seed(110411)
for epoch in range(50):
 order=trainidx[torch.randperm(len(trainidx),generator=generator)]
 for chunk in order.split(256):
  pred=model(xx[chunk]).squeeze(1);loss=((pred-y[chunk])**2).mean();opt.zero_grad();loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);opt.step()
with torch.no_grad():pred=model(xx).squeeze(1).numpy()
constant=float(y[tr].mean());target=y.numpy();pergame=[]
for gid in sorted(set(games[val])):
 sel=(games==gid);f=families[sel][0]
 pergame.append(dict(game=int(gid),family=str(f),critic_mse=float(np.mean((pred[sel]-target[sel])**2)),constant_mse=float(np.mean((constant-target[sel])**2)),zero_mse=float(np.mean(target[sel]**2))))
famdiff={f:np.array([g['critic_mse']-g['constant_mse'] for g in pergame if g['family']==f]) for f in validfam};clusters=list(famdiff.values());rng=np.random.default_rng(110411)
boot=[float(np.concatenate([clusters[i] for i in rng.integers(len(clusters),size=len(clusters))]).mean()) for _ in range(10000)];ci=list(map(float,np.quantile(boot,[.025,.975])))
validated=ci[1]<0
out.mkdir();torch.save(dict(architecture='jd-training-value-64-64-1-v1',state=model.state_dict(),mean=mean,std=std,clamp=5.,trained_prior_games=game_id,sources=sources,heldout_families=sorted(validfam),validated_against_constant=validated),out/'value.pt')
report=dict(scope='Training-only value-prediction test on PAST actor data; no actor update, gameplay or fuel saving claim',past_games=game_id,training_games=len(set(games[tr])),validation_games=len(set(games[val])),training_families=len(set(families[tr])),validation_families=len(validfam),states=len(x),states_per_game=32,parameters=sum(p.numel() for p in model.parameters()),epochs=50,constant_baseline=constant,train_mse=float(np.mean((pred[tr]-target[tr])**2)),validation_mse=float(np.mean((pred[val]-target[val])**2)),validation_constant_mse=float(np.mean((constant-target[val])**2)),validation_zero_mse=float(np.mean(target[val]**2)),heldout_family_cluster_95_mse_difference=ci,validated_against_constant=validated,split='8 fixed hash-selected training families held out; no development or confirmation maps used',limitations=['Rows within each game share terminal reward; validation and intervals group whole games/families.','Improved prediction does not prove lower policy-gradient variance or better playing strength.','A frozen baseline must precede the fresh actor collection; do not fit on the same returns before using it for that actor update.','Native trunk has stayed frozen; feature representation transfer needs rechecking if trunk is trained later.'],per_game=pergame)
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');(r.parent.parent/'outputs/rl-execution/TRAINING_VALUE_BASELINE.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='per_game'},indent=2))
