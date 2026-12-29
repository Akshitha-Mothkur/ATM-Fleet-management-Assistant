import sqlite3
from pathlib import Path

# Database path
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "atm_database.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def initialize_database():

    conn = get_connection()
    cursor = conn.cursor()

    # ATM table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS atms (
            atm_id TEXT PRIMARY KEY,
            location TEXT NOT NULL,
            status TEXT NOT NULL,
            cash_balance INTEGER NOT NULL,
            cash_capacity INTEGER NOT NULL,
            last_updated TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Error logs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS error_logs (
            error_id INTEGER PRIMARY KEY AUTOINCREMENT,
            atm_id TEXT NOT NULL,
            error_code TEXT,
            description TEXT,
            severity TEXT,
            reported_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (atm_id) REFERENCES atms(atm_id)
        )
    """)

    # Maintenance history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS maintenance (
            record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            atm_id TEXT NOT NULL,
            service_date TEXT,
            technician TEXT,
            description TEXT,
            FOREIGN KEY (atm_id) REFERENCES atms(atm_id)
        )
    """)

    # Service tickets table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS service_tickets (
            ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
            atm_id TEXT NOT NULL,
            issue TEXT NOT NULL,
            priority TEXT,
            status TEXT DEFAULT 'Open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (atm_id) REFERENCES atms(atm_id)
        )
    """)

    conn.commit()
    conn.close()

    print("Database initialized successfully!")


def insert_sample_data():

    conn = get_connection()
    cursor = conn.cursor()

    # Synthetic ATM records
    atms = [
        ("ATM001", "Dilsukhnagar", "Online", 360000, 500000),
        ("ATM002", "Ameerpet", "Offline", 225000, 500000),
        ("ATM003", "Raidurg", "Online", 60000, 500000),
        ("ATM004", "Kukatpally", "Online", 425000, 500000),
        ("ATM005", "LB Nagar", "Offline", 40000, 500000),
        ("ATM006", "Secunderabad", "Online", 300000, 500000)
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO atms
        (atm_id, location, status, cash_balance, cash_capacity)
        VALUES (?, ?, ?, ?, ?)
    """, atms)

    # Synthetic error logs
    error_logs = [
        (1, "ATM002", "DEMO_E101",
         "Cash dispenser malfunction", "High"),

        (2, "ATM005", "DEMO_E205",
         "Network connectivity failure", "High"),

        (3, "ATM003", "DEMO_W301",
         "Low cash warning", "Medium"),

        (4, "ATM005", "DEMO_W301",
         "Low cash warning", "Medium")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO error_logs
        (error_id, atm_id, error_code, description, severity)
        VALUES (?, ?, ?, ?, ?)
    """, error_logs)

    # Synthetic maintenance records
    maintenance = [
        (1, "ATM001", "2026-12-10",
         "Technician A", "Routine preventive maintenance"),

        (2, "ATM002", "2026-12-15",
         "Technician B", "Dispenser inspection"),

        (3, "ATM005", "2026-12-18",
         "Technician C", "Network module inspection")
    ]

    cursor.executemany("""
        INSERT OR IGNORE INTO maintenance
        (record_id, atm_id, service_date,
         technician, description)
        VALUES (?, ?, ?, ?, ?)
    """, maintenance)

    conn.commit()
    conn.close()

    print("Sample data inserted successfully!")


def view_atms():

    conn = get_connection()

    rows = conn.execute("SELECT * FROM atms").fetchall()

    for row in rows:
        print(dict(row))

    conn.close()

# Database query helper
def fetch_records(query, params=()):

    conn = get_connection()

    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    finally:
        conn.close()
        
if __name__ == "__main__":

    initialize_database()
    insert_sample_data()
    view_atms()