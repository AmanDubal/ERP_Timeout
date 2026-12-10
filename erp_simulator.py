import sqlite3
from pathlib import Path

class SimulatedERP:
    """A local stand-in for an ERP with no API."""
    def __init__(self, db_path="erp.sqlite", timeout_after_save_refs=None):
        self.db_path = Path(db_path)
        self.timeout_after_save_refs = set(timeout_after_save_refs or [])
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        with self._connect() as con:
            con.execute("""
                CREATE TABLE IF NOT EXISTS erp_entries (
                    reference TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                )
            """)

    def find_by_reference(self, reference):
        with self._connect() as con:
            row = con.execute(
                "SELECT reference FROM erp_entries WHERE reference = ?",
                (reference,)
            ).fetchone()
        return row is not None

    def save_entry(self, reference, payload):
        # The unique constraint is an additional safeguard against duplicates.
        with self._connect() as con:
            con.execute(
                "INSERT OR IGNORE INTO erp_entries(reference, payload) VALUES (?, ?)",
                (reference, payload)
            )

        # Simulate the dangerous case: ERP saved the row, but the caller
        # received a timeout instead of a success response.
        if reference in self.timeout_after_save_refs:
            self.timeout_after_save_refs.remove(reference)
            raise TimeoutError("ERP response timed out after saving the entry")
