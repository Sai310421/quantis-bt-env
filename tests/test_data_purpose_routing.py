import json
import tempfile
import unittest
from pathlib import Path
from data_registry import DataRegistry

class TestDataPurposeRouting(unittest.TestCase):
    def test_routes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"catalog.json"
            p.write_text(json.dumps({"datasets":[
                {"symbol":"XAUUSD","timeframe":"M1","path":"bars","kind":"bar"},
                {"symbol":"XAUUSD","timeframe":"M1","path":"ticks","kind":"tick","bid_ask":True},
                {"symbol":"BTCUSD","timeframe":"M1","path":"btc","kind":"bar"}
            ]}))
            r=DataRegistry(p)
            self.assertEqual(r.resolve("XAUUSD","M1","edge_research").path,"bars")
            for purpose in ("entry_validation","execution_bt","tick_edge_research"):
                self.assertEqual(r.resolve("XAUUSD","M1",purpose).path,"ticks")
                with self.assertRaises(FileNotFoundError):
                    r.resolve("BTCUSD","M1",purpose)
            self.assertEqual(r.resolve("XAUUSD","M1").path,"ticks")
            with self.assertRaises(ValueError):
                r.resolve("XAUUSD","M1","unknown")

if __name__=="__main__":
    unittest.main()
