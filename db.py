import os
from pathlib import Path
import sqlite3

DB_PATH = os.getenv("PPA_DB_PATH", str(Path(__file__).parent/"ppa_runs.db"))

SCHEMA = """ 

CREATE TABLE IF NOT EXISTS runs(
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    design TEXT NOT NULL,
    config TEXT NOT NULL,
    wns_ns REAL,
    tns_ns REAL,
    area_um2 REAL,
    power_mw REAL,
    freq_mhz REAL,
    created_at TEXT DEFAULT (datetime('now'))
);
"""

def get_conn()->sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db()->None:
    with get_conn() as conn:
        conn.execute(SCHEMA)

