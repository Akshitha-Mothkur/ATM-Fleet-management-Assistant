from database import fetch_records


def get_fleet_summary() -> dict:
    """Retrieve overall ATM fleet statistics."""

    rows = fetch_records("""
        SELECT
            COUNT(*) AS total,

            SUM(CASE WHEN status = 'Online'
                THEN 1 ELSE 0 END) AS online,

            SUM(CASE WHEN status = 'Offline'
                THEN 1 ELSE 0 END) AS offline,

            SUM(CASE WHEN status = 'Under Maintenance'
                THEN 1 ELSE 0 END) AS maintenance

        FROM atms
    """)

    return rows[0]


def get_fleet_records() -> list[dict]:
    """Retrieve operational and cash information
    for all ATMs in the fleet."""

    return fetch_records("""
        SELECT
            atm_id,
            location,
            status,
            cash_balance,
            cash_capacity,

            ROUND(
                cash_balance * 100.0 / cash_capacity,
                2
            ) AS cash_percentage

        FROM atms
        ORDER BY atm_id
    """)