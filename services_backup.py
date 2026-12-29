from database import get_connection


# Database query helper
def fetch_records(query, params=()):

    conn = get_connection()

    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    finally:
        conn.close()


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


# Service 3: Cash levels
def check_cash_level(
    atm_id: str = "",
    threshold: float = 20
) -> list[dict]:
    """Retrieve the cash level of a specific ATM.
    If no ATM ID is provided, return all ATMs with
    cash percentages below the specified threshold."""

    query = """
        SELECT
            atm_id,
            location,
            cash_balance,
            cash_capacity,
            ROUND(
                cash_balance * 100.0 / cash_capacity,
                2
            ) AS cash_percentage
        FROM atms
    """

    if atm_id.strip():

        query += " WHERE atm_id = ?"

        return fetch_records(
            query,
            (atm_id.upper().strip(),)
        )

    if not 0 <= threshold <= 100:
        raise ValueError(
            "Threshold must be between 0 and 100."
        )

    query += """
        WHERE cash_balance * 100.0 / cash_capacity < ?
        ORDER BY cash_percentage ASC
    """

    return fetch_records(query, (threshold,))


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

#Service 6: Create service ticket
def create_ticket(
    atm_id: str,
    issue: str,
    priority: str
) -> dict:

    atm_id = atm_id.strip().upper()
    issue = issue.strip()
    priority = priority.strip().title()

    if not issue:
        return {"error": "Issue cannot be empty"}

    if priority not in ["Low", "Medium", "High", "Critical"]:
        return {"error": "Invalid priority"}

    conn = get_connection()

    try:

        atm = conn.execute(
            "SELECT atm_id FROM atms WHERE atm_id = ?",
            (atm_id,)
        ).fetchone()

        if not atm:
            return {"error": "ATM not found"}

        cursor = conn.execute("""
            INSERT INTO service_tickets
            (atm_id, issue, priority, status)
            VALUES (?, ?, ?, 'Open')
        """, (atm_id, issue, priority))

        conn.commit()

        return {
            "ticket_id": cursor.lastrowid,
            "atm_id": atm_id,
            "issue": issue,
            "priority": priority,
            "status": "Open"
        }

    finally:
        conn.close()