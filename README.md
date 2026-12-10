# Duplicate-safe ERP entry poster

A small Python demonstration of posting entries to a simulated ERP that has no API.

## What it demonstrates

- A stable unique reference is used to identify each entry.
- The script checks the ERP for that reference before posting.
- If `save_entry()` times out, the script changes the local status to `Verify` and checks the ERP again.
- A record found after a timeout is marked `Saved`; it is not posted again.
- Each entry's status and attempt count are persisted in SQLite.
- A failed entry produces one clear `ALERT:` line.

## Requirements

Python 3.9+; no third-party packages required.

## Run the timeout-after-save demonstration

```bash
python poster.py --reference INV-2026-001 --simulate-timeout-after-save
```

Expected output on a clean run:

```text
INV-2026-001: save timed out; verifying reference...
INV-2026-001: found in ERP after timeout; marked Saved (no retry).
```

The ERP record is stored in `erp.sqlite`; tracking status is stored in `tracker.sqlite`.

## Safe rerun

Run the same command again. The script finds `INV-2026-001` already in the ERP and marks it `Saved` without posting it again.

## Important real-world integration note

`erp_simulator.py` is a local stand-in for the ERP. For a real ERP with no API, replace `SimulatedERP` with a browser/UI automation adapter (for example, Selenium or Playwright). Implement `find_by_reference()` by searching the ERP screen for the exact unique reference, and implement `save_entry()` by filling and submitting the form. Keep the same verification-before-retry logic. UI automation must wait for the ERP's actual search results and should not assume that a click means a save succeeded.

The ERP itself should enforce uniqueness on the reference if possible. A local pre-check alone cannot eliminate every race condition if another user or process can post the same reference concurrently.
