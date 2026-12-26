import unittest
import numpy as np
import pandas as pd
from edge_research import discover

class TestEdgeResearch(unittest.TestCase):
    def bars(self):
        c=np.arange(100.,300.)
        return pd.DataFrame({"open":c-.2,"high":c+.1,"low":c-.3,"close":c},index=pd.date_range("2024-01-01",periods=len(c),freq="min",tz="UTC"))
    def test_candidates_not_approved(self):
        r=discover(self.bars(),min_samples=5)
        self.assertFalse(r["execution_approved"])
        self.assertTrue(any(x["status"]=="TICK_CANDIDATE" for x in r["candidates"]))
    def test_reject_unordered(self):
        with self.assertRaises(ValueError):
            discover(self.bars().iloc[::-1])
    def test_reject_invalid_ohlc(self):
        d=self.bars()
        d.iloc[0,d.columns.get_loc("high")]=1
        with self.assertRaises(ValueError):
            discover(d)
    def test_holdout_does_not_change_training_statistics(self):
        d=self.bars()
        a=discover(d,min_samples=5)
        d.iloc[140:]*=2
        b=discover(d,min_samples=5)
        self.assertEqual([(x["edge_id"],x["train_n"],x["train_mean"]) for x in a["candidates"]],
                         [(x["edge_id"],x["train_n"],x["train_mean"]) for x in b["candidates"]])
