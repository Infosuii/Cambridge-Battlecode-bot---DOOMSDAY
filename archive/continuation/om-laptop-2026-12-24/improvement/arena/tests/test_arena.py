import sys, unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import arena as A
class Gates(unittest.TestCase):
 def test_no_games(self): self.assertFalse(A.gate([])['promote'])
 def test_no_effect(self): self.assertFalse(A.gate([[0]*5 for _ in range(40)])['promote'])
 def test_small_sample(self): self.assertFalse(A.gate([[1]*5])['promote'])
 def test_large_positive(self): self.assertTrue(A.gate([[1,1,0,0,0] for _ in range(40)])['promote'])
 def test_cluster_uncertainty(self):
  c=[[1]*5 for _ in range(21)]+[[-1]*5 for _ in range(19)]
  self.assertFalse(A.gate(c)['promote'])
 def test_short_game_no_future_features(self):
  g={'rounds':200,'teams':[{'us':u,'s':{**{k:[10]*8 for k in ('earned','collec','submit','deaths','monste','champi')},'lost':0,'camp':0}} for u in (True,False)]}
  self.assertIn('earned@100',A.features(g));self.assertNotIn('earned@600',A.features(g))
 def test_daily_account_budget(self):
  with tempfile.TemporaryDirectory() as d,patch.object(A,'DATA',Path(d)):
   A.agent_budget()
   with self.assertRaises(RuntimeError):A.agent_budget()
 def test_recover_known_candidate(self):
  with tempfile.TemporaryDirectory() as d,patch.object(A,'DATA',Path(d)):
   A.save('transaction.json',dict(champion=109,candidate_version=112,complete=False))
   with patch.object(A,'live',return_value=(112,{})),patch.object(A,'activate') as act:
    A.recover();act.assert_called_once_with(109)
 def test_recover_teammate_change(self):
  with tempfile.TemporaryDirectory() as d,patch.object(A,'DATA',Path(d)):
   A.save('transaction.json',dict(champion=109,candidate_version=112,complete=False))
   with patch.object(A,'live',return_value=(113,{})),patch.object(A,'activate') as act:
    with self.assertRaises(RuntimeError):A.recover()
    act.assert_not_called()
 def test_ambiguous_upload_blocks(self):
  with tempfile.TemporaryDirectory() as d,patch.object(A,'DATA',Path(d)):
   A.save('transaction.json',dict(champion=109,candidate_version=None,complete=False))
   with patch.object(A,'live',return_value=(112,{})):
    with self.assertRaises(RuntimeError):A.recover()
if __name__=='__main__':unittest.main()
