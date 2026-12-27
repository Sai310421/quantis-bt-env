"""Independently stream raw QuoteTick parquet, without trusting manifest counters."""
from datetime import datetime, timezone
from pathlib import Path
import math


def scan_quote_parquet(root, instrument_id="XAUUSD.SIM"):
    import pyarrow.parquet as pq
    files=sorted(Path(root).rglob('*.parquet'))
    if not files:
        raise ValueError('quote_parquet_missing')
    total=0; first=None; last=None; days=set(); hours=set(); date_cache={}; file_intervals=[]
    for path in files:
        pf=pq.ParquetFile(path)
        cols=set(pf.schema_arrow.names)
        if not {'ts_event','bid_price','ask_price'} <= cols:
            # Instrument metadata parquet is allowed, but only quote files are counted.
            if 'quote_tick' in path.as_posix().lower():
                raise ValueError('quote_schema_invalid:'+str(path))
            continue
        if instrument_id not in path.parts:
            raise ValueError('quote_instrument_path_mismatch:'+str(path))
        previous=None; file_first=None
        for batch in pf.iter_batches(batch_size=65536,columns=['ts_event','bid_price','ask_price']):
            for ts,bid,ask in zip(*(batch.column(i).to_pylist() for i in range(3))):
                if type(ts) is not int or ts<=0 or (previous is not None and ts<previous):
                    raise ValueError('quote_timestamp_invalid_or_unsorted')
                def price(x):
                    if isinstance(x,bytes):
                        if len(x) not in (8,16):raise ValueError('quote_price_encoding_invalid')
                        return int.from_bytes(x,'little',signed=True)
                    if x is None or not math.isfinite(float(x)):raise ValueError('quote_price_invalid')
                    return x
                bid,ask=price(bid),price(ask)
                if not 0<bid<=ask:raise ValueError('quote_price_crossed_or_invalid')
                previous=ts; total+=1; file_first=ts if file_first is None else file_first
                first=ts if first is None else min(first,ts);last=ts if last is None else max(last,ts)
                hours.add(ts//3_600_000_000_000)
                day=ts//86_400_000_000_000
                if day not in date_cache:date_cache[day]=datetime.fromtimestamp(day*86400,timezone.utc).date().isoformat()
                days.add(date_cache[day])
        if file_first is not None:file_intervals.append((file_first,previous))
        print(f"QUOTE_SCAN_HEARTBEAT file={path.name} cumulative_ticks={total}",flush=True)
    file_intervals.sort()
    if any(a[1]>b[0] for a,b in zip(file_intervals,file_intervals[1:])):
        raise ValueError('quote_file_intervals_overlap')
    if not total:raise ValueError('quote_events_missing')
    return {'ticks':total,'first_ts_ns':first,'last_ts_ns':last,'utc_trading_dates':sorted(days),'hour_count':len(hours),'utc_quote_hours':sorted(hours)}
