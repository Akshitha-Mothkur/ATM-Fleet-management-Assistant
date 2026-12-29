from database import fetch_records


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