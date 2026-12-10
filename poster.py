import argparse
import sqlite3
from pathlib import Path
from erp_simulator import SimulatedERP

VALID_STATUSES = {"Pending", "Verify", "Saved", "Failed"}

class EntryTracker:
    def __init__(self, db_path="tracker.sqlite"):
        self.db_path = Path(db_path)
        with sqlite3.connect(self.db_path) as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS entry_status (
                    reference TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT
                )
            """)

    def set_status(self, reference, payload, status, attempts, error=None):
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {status}")
        with sqlite3.connect(self.db_path) as con:
            con.execute("""
                INSERT INTO entry_status(reference, payload, status, attempts, last_error)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(reference) DO UPDATE SET
                    payload=excluded.payload,
                    status=excluded.status,
                    attempts=excluded.attempts,
                    last_error=excluded.last_error
            """, (reference, payload, status, attempts, error))

    def get_status(self, reference):
        with sqlite3.connect(self.db_path) as con:
            return con.execute(
                "SELECT status FROM entry_status WHERE reference = ?",
                (reference,)
            ).fetchone()

def post_entry(erp, tracker, reference, payload, max_attempts=2):
    """Post once, verifying the unique reference before every possible retry."""
    attempts = 0
    tracker.set_status(reference, payload, "Pending", attempts)

    # Initial check also makes rerunning the script safe.
    if erp.find_by_reference(reference):
        tracker.set_status(reference, payload, "Saved", attempts)
        print(f"{reference}: already present in ERP; marked Saved (no repost).")
        return "Saved"

    while attempts < max_attempts:
        attempts += 1
        try:
            erp.save_entry(reference, payload)
        except TimeoutError as exc:
            tracker.set_status(reference, payload, "Verify", attempts, str(exc))
            print(f"{reference}: save timed out; verifying reference...")
            if erp.find_by_reference(reference):
                tracker.set_status(reference, payload, "Saved", attempts)
                print(f"{reference}: found in ERP after timeout; marked Saved (no retry).")
                return "Saved"

            # Crucial: verify again immediately before retrying.
            if erp.find_by_reference(reference):
                tracker.set_status(reference, payload, "Saved", attempts)
                print(f"{reference}: found before retry; marked Saved (no repost).")
                return "Saved"
            continue
        except Exception as exc:
            tracker.set_status(reference, payload, "Failed", attempts, str(exc))
            print(f"ALERT: {reference} FAILED after {attempts} attempt(s): {exc}")
            return "Failed"
        else:
            # Verify the record rather than trusting only the return path.
            if erp.find_by_reference(reference):
                tracker.set_status(reference, payload, "Saved", attempts)
                print(f"{reference}: saved successfully.")
                return "Saved"

    tracker.set_status(reference, payload, "Failed", attempts, "Not found after retries")
    print(f"ALERT: {reference} FAILED after {attempts} attempt(s): not found in ERP.")
    return "Failed"

def main():
    parser = argparse.ArgumentParser(description="Duplicate-safe simulated ERP poster")
    parser.add_argument("--reference", default="INV-2026-001")
    parser.add_argument("--payload", default="Customer=ACME; Amount=12500")
    parser.add_argument("--erp-db", default="erp.sqlite")
    parser.add_argument("--tracker-db", default="tracker.sqlite")
    parser.add_argument("--simulate-timeout-after-save", action="store_true")
    args = parser.parse_args()

    timeout_refs = {args.reference} if args.simulate_timeout_after_save else set()
    erp = SimulatedERP(args.erp_db, timeout_after_save_refs=timeout_refs)
    tracker = EntryTracker(args.tracker_db)
    post_entry(erp, tracker, args.reference, args.payload)

if __name__ == "__main__":
    main()
