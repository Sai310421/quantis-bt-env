# Phase 4 — Existing Raw Bid/Ask Nautilus runtime connection

Status: **IMPLEMENTED**.

QUANTIS does not attempt to restore the xauusd-data Actions cache from quantis-bt-env. GitHub Actions caches are repository scoped. Execution remains in Sai310421/xauusd-data, where the verified Raw Bid/Ask catalog/cache and guard already live.

Flow:
1. quantis-bt-env parses source, builds IR and passes Phase-3 semantic gate.
2. Source Bundle workflow emits generated_strategy.py, strategy_ir.json and runtime_contract.json.
3. xauusd-data QUANTIS Raw BidAsk Runtime workflow restores its repository-local Raw catalog cache.
4. raw_bidask_catalog_guard.py enforces COMPLETE / RAW_BIDASK / no OHLC fallback / ticks present.
5. The bundle is downloaded cross-repository.
6. Strategy SHA-256 and runtime contract are verified.
7. ParquetDataCatalog loads QuoteTick and BacktestEngine executes the generated Strategy.
8. Runtime evidence is uploaded as an artifact.

Security/configuration prerequisite:
- xauusd-data must contain an Actions secret named QUANTIS_ARTIFACT_TOKEN with read access sufficient to download the private quantis-bt-env workflow artifact.
- The standard per-run GITHUB_TOKEN is not assumed to provide cross-repository private artifact access.

Known data limitation:
- Current verified cache key is the existing 30-day dataset: raw-bidask-duka-6sym-2026-07-27-30d-v2.
- This is enough to prove the Phase-4 connection, but it is NOT the user's desired final 90-business-day validation dataset. Phase 5 must not claim final validation until the longer dataset is available.

Completion criterion:
- The software boundary and fail-closed runtime contract are implemented.
- Actual workflow execution is Phase 5 evidence, not Phase 4 implementation evidence.
