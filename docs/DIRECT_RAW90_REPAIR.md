# Direct Raw Bid/Ask path (not production approval)

The previous mirror gate remains intact. Direct-source repair is an independent
route, with exact event order (including equal-time duplicates), raw Bid/Ask,
and float32 volume roundtrip checks. A missing hour, tampered bytes, timestamp,
price, size, count, or extra tick fails closed. No OHLC or synthetic depth.
Size is in the source encoding, not certified broker executable depth.

## Empirical source probe
Upstream run https://github.com/Sai310421/xauusd-duka-feed/actions/runs/52070908647
at 9e52a5ac9f74d236e56314f3f04a5d18695b6d0d, artifact 17960905542
SHA256 fd60ff3662d59595d31fca755073c9a8f1e3e13fa6adbd709eb405ca674de570.
Four hours fetched directly: 2026-08-24 19 UTC (12031), 12 UTC (15462),
2026-11-12 00 UTC (23444), 12 UTC (17423). Both noon hours were absent
from legacy daily CSVs. Total 68360 source ticks. Local actual Nautilus
1.230.0 roundtrip verified all 68360 raw events; no missing or extra ticks.
`PYTHONPATH=. python tools/direct_probe_roundtrip.py --raw <extracted-probe> --catalog <new-dir>`
is a reproducible diagnostic, not a market-calendar certification.

## Full retrieval
Upstream candidate schedule uses ordinary New York bullion hours for 90
weekday sessions, not a certified calendar. Special hours remain unresolved.
Source: https://www.dukascopy.com/swiss/english/forex/forex-trading-accounts/link/
Holiday reference: https://www.dukascopy.com/swiss/english/marketwatch/trading-breaks-calendar/
Absence of quotes is not evidence of closure. Upstream candidate artifacts
cannot pass the direct gate until a separately verified calendar and receipt
are available. Build with `python direct_catalog_builder.py --help`, then
audit with `python direct_catalog_gate.py --help`. Pins must be received
independently of the supplied files. Candidate artifacts are not automatically
promoted or substituted for the current registry. Final E2E and MT5 parity
remain unaccepted.


## Historical broker evidence (separate from source data)
The finalizer now requires an independently pinned `broker-historical-cost/1`
JSON with symbol/account currency/type, complete dated commission and leverage
intervals, the actual rollover timestamps and signed USD-per-lot long/short
charges, and source references. A zero rate must be explicitly evidenced.
Every realized trade uses fill-price PnL (spread and simulated slippage already
in the fills) minus commission and signed swap. No cashback is included.
The gate validates ledger arithmetic but does not certify runtime margin
application, true broker fill behavior, or MT5 equivalence. The profile and
reconciliation are bound into final independent acceptance attestation.
A profile with assumed or current-only rates cannot be used as historical proof.
