#!/usr/bin/env python3
# backend/auto_fetch.py
"""
Production-ready auto_fetch script for DotA Insight Pro.

Features:
- Batch fetching from STRATZ (GraphQL) with fallback to OpenDota.
- Normalization to internal schema (using data_ingest.normalize_* functions).
- Deduplication + insertion into SQLite via backend.db.insert_match_normalized.
- Raw-batch saving to data/raw_batches/, and checkpointing (resume support).
- Exponential backoff & retry handling.
- Parallel fetching of OpenDota match details (configurable workers).
- CLI args for start_offset, max_matches, batch_size, workers, save_raw, throttle.

Usage:
    python backend/auto_fetch.py [start_offset] [max_matches] [batch_size] [workers] [save_raw] [throttle]
"""
import os
import sys
import time
import json
import math
import threading
import concurrent.futures
from datetime import datetime
from typing import List

from backend.data_ingest import (
    fetch_matches_stratz,
    fetch_pro_matches_opendota,
    fetch_match_detail_opendota,
    normalize_stratz_match,
    normalize_opendota_match,
)
from backend.db import insert_match_normalized
from backend.utils import info, warn, error
from config import (
    BATCH_SIZE,
    MAX_MATCHES,
    RATE_LIMIT_SLEEP,
    MAX_RETRIES,
    FETCH_START_OFFSET,
    DATA_DIR,
)

DEFAULT_WORKERS = 6
RAW_SAVE_DIR = os.path.join(DATA_DIR, "raw_batches")
CHECKPOINT_FILE = os.path.join(DATA_DIR, "fetch_checkpoint.json")
os.makedirs(RAW_SAVE_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

_total_inserted_lock = threading.Lock()
_total_inserted = 0

def load_checkpoint():
    if os.path.exists(CHECKPOINT_FILE):
        try:
            return json.load(open(CHECKPOINT_FILE, "r", encoding="utf-8"))
        except Exception as e:
            warn(f"Could not read checkpoint: {e}")
    return {"offset": FETCH_START_OFFSET, "total_inserted": 0}

def save_checkpoint(offset, total_inserted):
    try:
        json.dump({"offset": offset, "total_inserted": total_inserted, "ts": int(time.time())},
                  open(CHECKPOINT_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception as e:
        warn(f"Failed to save checkpoint: {e}")

def save_raw_batch(offset, batch_data):
    ts = int(time.time())
    name = f"batch_{offset}_{ts}.json"
    path = os.path.join(RAW_SAVE_DIR, name)
    try:
        json.dump(batch_data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
        info(f"Saved raw batch to {path}")
    except Exception as e:
        warn(f"Failed to save raw batch: {e}")

def safe_insert_normalized(nm):
    try:
        ok = insert_match_normalized(nm)
        return bool(ok)
    except Exception as e:
        error(f"DB insert error for match {nm.get('match_id')}: {e}")
        return False

def fetch_opendota_details_parallel(ids: List[int], workers: int, throttle: float):
    results = []
    def worker_fetch(mid):
        tries = 0
        backoff = 1.0
        while tries < MAX_RETRIES:
            try:
                detail = fetch_match_detail_opendota(mid)
                if detail:
                    nm = normalize_opendota_match(detail)
                    return nm
                else:
                    tries += 1
                    time.sleep(backoff)
                    backoff *= 2
            except Exception as e:
                tries += 1
                warn(f"Error fetching detail {mid}: {e}; retry {tries}")
                time.sleep(backoff)
                backoff *= 2
        warn(f"Failed to fetch OpenDota detail for match {mid} after {MAX_RETRIES} retries")
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(worker_fetch, mid): mid for mid in ids}
        for fut in concurrent.futures.as_completed(futures):
            mid = futures[fut]
            try:
                nm = fut.result()
                if nm:
                    results.append(nm)
            except Exception as e:
                warn(f"Exception in future for {mid}: {e}")
            if throttle and throttle > 0:
                time.sleep(throttle / max(1, workers))
    return results

def process_normalized_batch(normalized_batch: List[dict], save_raw: bool):
    inserted = 0
    for nm in normalized_batch:
        if not nm or "match_id" not in nm:
            continue
        ok = safe_insert_normalized(nm)
        if ok:
            inserted += 1
    if save_raw:
        try:
            raw_batch = [nm.get("raw") or {} for nm in normalized_batch]
            ts = int(time.time())
            fname = os.path.join(RAW_SAVE_DIR, f"inserted_{inserted}_{ts}.json")
            json.dump(raw_batch, open(fname, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception as e:
            warn(f"Error saving inserted raw batch: {e}")
    return inserted

def exponential_backoff_sleep(attempt, base=1.0, cap=60.0):
    s = min(cap, base * (2 ** attempt) + (0.1 * (attempt)))
    time.sleep(s)

def run_fetch(start_offset=None, max_matches=None, batch_size=None, workers=None, save_raw=True, throttle=None):
    global _total_inserted
    cp = load_checkpoint()
    offset = start_offset if start_offset is not None else cp.get("offset", FETCH_START_OFFSET)
    total_inserted = cp.get("total_inserted", 0) if (_total_inserted == 0) else _total_inserted

    batch_size = batch_size or BATCH_SIZE
    max_matches = max_matches if max_matches is not None else MAX_MATCHES
    workers = workers or DEFAULT_WORKERS
    throttle = throttle if throttle is not None else RATE_LIMIT_SLEEP

    info(f"Starting auto-fetch: offset={offset}, target_max={max_matches}, batch_size={batch_size}, workers={workers}, throttle={throttle}")

    attempt = 0
    while True:
        if max_matches and total_inserted >= max_matches:
            info(f"Target reached: total_inserted={total_inserted} >= max_matches={max_matches}")
            save_checkpoint(offset, total_inserted)
            break

        info(f"Requesting STRATZ batch offset={offset} size={batch_size}")
        try:
            matches = fetch_matches_stratz(limit=batch_size, offset=offset)
        except Exception as e:
            error(f"Exception fetching from Stratz: {e}")
            matches = []

        normalized_batch = []
        if matches:
            for m in matches:
                try:
                    nm = normalize_stratz_match(m)
                    if nm:
                        normalized_batch.append(nm)
                except Exception as e:
                    warn(f"Normalization error for stratz match: {e}")
            if save_raw:
                try:
                    save_raw_batch(offset, matches)
                except Exception:
                    pass
        else:
            info("No matches from STRATZ or Stratz returned empty; falling back to OpenDota proMatches")
            try:
                lightweight = fetch_pro_matches_opendota(limit=batch_size, offset=offset)
            except Exception as e:
                error(f"OpenDota proMatches exception: {e}")
                lightweight = []

            mids = []
            for lm in lightweight:
                mid = lm.get("match_id") or lm.get("id")
                if mid:
                    mids.append(int(mid))

            if mids:
                info(f"Fetched {len(mids)} proMatches ids from OpenDota; fetching details in parallel (workers={workers})")
                details = fetch_opendota_details_parallel(mids, workers=workers, throttle=throttle)
                normalized_batch = [nm for nm in details if nm]
                if save_raw:
                    save_raw_batch(offset, lightweight)
            else:
                info("No lightweight matches from OpenDota fallback either - sleeping and retrying")
                attempt += 1
                exponential_backoff_sleep(attempt, base=RATE_LIMIT_SLEEP)
                if attempt > MAX_RETRIES:
                    warn("Max retries reached with empty results. Exiting fetch loop.")
                    break
                continue

        attempt = 0

        if normalized_batch:
            inserted = process_normalized_batch(normalized_batch, save_raw=save_raw)
            with _total_inserted_lock:
                _total_inserted += inserted
                total_inserted = _total_inserted
            info(f"Inserted {inserted}/{len(normalized_batch)} matches from offset {offset}; total_inserted={total_inserted}")
        else:
            info(f"No normalized matches to insert for offset {offset}")

        offset += batch_size
        save_checkpoint(offset, total_inserted)

        if throttle and throttle > 0:
            time.sleep(throttle)

        if not normalized_batch:
            warn("Empty normalized batch processed; sleeping longer before next attempt")
            time.sleep(max(5.0, throttle * 5))

    info("Auto-fetch finished.")
    return total_inserted

if __name__ == "__main__":
    try:
        argv = sys.argv[1:]
        start_offset = int(argv[0]) if len(argv) >= 1 and argv[0] != "-" else None
        max_matches = int(argv[1]) if len(argv) >= 2 and argv[1] != "-" else None
        batch_size = int(argv[2]) if len(argv) >= 3 and argv[2] != "-" else None
        workers = int(argv[3]) if len(argv) >= 4 and argv[3] != "-" else None
        save_raw = bool(int(argv[4])) if len(argv) >= 5 and argv[4] != "-" else True
        throttle = float(argv[5]) if len(argv) >= 6 and argv[5] != "-" else None
    except Exception as e:
        warn(f"Error parsing CLI args: {e}")
        start_offset = None; max_matches = None; batch_size = None; workers = None; save_raw = True; throttle = None

    run_fetch(start_offset=start_offset, max_matches=max_matches, batch_size=batch_size, workers=workers, save_raw=save_raw, throttle=throttle)