# Existing Nautilus runtime integration

QUANTIS does not replace the existing XAUUSD Nautilus runtime.

Verified reusable runtime in `Sai310421/xauusd-data`:
- NautilusTrader pinned to 1.230.0
- Ubuntu 24.04 / Python 3.12 GitHub Actions
- `ParquetDataCatalog`
- `QuoteTick` Raw Bid/Ask
- cache path `catalog/raw_bidask`
- cache key `raw-bidask-duka-6sym-2026-07-27-30d-v2`
- mandatory `raw_bidask_catalog_guard.py`
- existing causal workflow: `g75-tsugi-causal-rawtick-bt.yml`

The generic `ae-nautilus-bt-hub.yml` is NOT treated as a production strategy runner because its own manifest states that it currently proves pinned Nautilus smoke/compatibility only.

QUANTIS integration therefore reuses the causal/raw-tick execution pattern, while adding the missing source -> semantic IR -> Nautilus Strategy adapter in front of it.
