from database import fetch_records

# Service 4: Error logs
def get_atm_errors(atm_id: str) -> list[dict]:
    """Retrieve historical errors reported for a specific
    ATM, including descriptions, severity and timestamps."""

    return fetch_records("""
        SELECT *
        FROM error_logs
        WHERE atm_id = ?
        ORDER BY reported_at DESC
    """, (atm_id.upper().strip(),))


# Service 5: Maintenance history
def get_maintenance_history(atm_id: str) -> list[dict]:
    """Retrieve previous maintenance records of a
    specific ATM."""

    return fetch_records("""
        SELECT *
        FROM maintenance
        WHERE atm_id = ?
        ORDER BY service_date DESC
    """, (atm_id.upper().strip(),))