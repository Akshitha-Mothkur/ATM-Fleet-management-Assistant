from database import fetch_records

# Service 1: ATM status
def get_atm_status(atm_id: str) -> dict:
    """Retrieve the operational status, location and cash
    information of a specific ATM using its ATM ID."""

    rows = fetch_records("""
        SELECT *
        FROM atms
        WHERE atm_id = ?
    """, (atm_id.upper().strip(),))

    if not rows:
        return {"error": "ATM not found"}

    return rows[0]


# Service 2: Offline ATMs
def list_offline_atms() -> list[dict]:
    """Retrieve all ATMs that are currently offline."""

    return fetch_records("""
        SELECT atm_id, location, status
        FROM atms
        WHERE status = 'Offline'
    """)
