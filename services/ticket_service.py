from database import get_connection, fetch_records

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

def get_recent_tickets() -> list[dict]:
    """Retrieve the 20 most recent service tickets."""

    return fetch_records("""
        SELECT
            ticket_id,
            atm_id,
            issue,
            priority,
            status,
            created_at
        FROM service_tickets
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 20
    """)