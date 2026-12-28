import random
from datetime import datetime, timedelta

from database import get_connection, initialize_database

# Reproducible dataset
random.seed(42)

locations = [
    "Dilsukhnagar", "Ameerpet", "Raidurg", "Kukatpally",
    "LB Nagar", "Secunderabad", "Hitech City",
    "Madhapur", "Gachibowli", "Uppal",
    "Mehdipatnam", "Begumpet", "Lakdikapul",
    "Koti", "Abids", "Banjara Hills",
    "Jubilee Hills", "Miyapur", "Nampally",
    "Hayathnagar"
]

error_types = [
    ("DEMO_E101", "Cash dispenser malfunction", "High"),
    ("DEMO_E205", "Network connectivity failure", "High"),
    ("DEMO_E102", "Card reader malfunction", "High"),
    ("DEMO_E103", "Receipt printer failure", "Medium"),
    ("DEMO_E104", "Touchscreen malfunction", "Medium"),
    ("DEMO_E105", "Power supply failure", "Critical"),
    ("DEMO_E106", "Software communication error", "High"),
    ("DEMO_W302", "Receipt paper low", "Low")
]

maintenance_types = [
    "Routine preventive maintenance",
    "Cash dispenser inspection",
    "Card reader replacement",
    "Network module inspection",
    "Software update",
    "Screen calibration",
    "Printer maintenance"
]

technicians = [
    "Technician A",
    "Technician B",
    "Technician C",
    "Technician D",
    "Technician E"
]


def random_date(days=90):

    date = datetime.now() - timedelta(
        days=random.randint(0, days)
    )

    return date.strftime("%Y-%m-%d %H:%M:%S")


def generate_data():

    initialize_database()

    conn = get_connection()
    cursor = conn.cursor()

    # Clear old synthetic data.
    # Child tables must be cleared first.
    cursor.execute("DELETE FROM service_tickets")
    cursor.execute("DELETE FROM maintenance")
    cursor.execute("DELETE FROM error_logs")
    cursor.execute("DELETE FROM atms")

    # 1. Generate 100 ATMs
    statuses = (
        ["Online"] * 75 +
        ["Offline"] * 18 +
        ["Under Maintenance"] * 7
    )

    random.shuffle(statuses)

    atm_ids = []
    low_cash_atms = []

    for i in range(1, 101):

        atm_id = f"ATM{i:03d}"
        atm_ids.append(atm_id)

        capacity = random.choice([
            500000, 750000, 1000000
        ])

        cash_percentage = random.randint(5, 100)
        balance = int(capacity * cash_percentage / 100)

        if cash_percentage < 20:
            low_cash_atms.append(atm_id)

        cursor.execute("""
            INSERT INTO atms
            (atm_id, location, status,
             cash_balance, cash_capacity, last_updated)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            atm_id,
            random.choice(locations),
            statuses[i - 1],
            balance,
            capacity,
            random_date(0)
        ))

    # 2. Generate consistent low-cash warnings
    for atm_id in low_cash_atms:

        cursor.execute("""
            INSERT INTO error_logs
            (atm_id, error_code, description,
             severity, reported_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            atm_id,
            "DEMO_W301",
            "Low cash warning",
            "Medium",
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    # 3. Generate remaining historical error logs
    remaining = 300 - len(low_cash_atms)

    for _ in range(remaining):

        code, description, severity = random.choice(
            error_types
        )

        cursor.execute("""
            INSERT INTO error_logs
            (atm_id, error_code, description,
             severity, reported_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            random.choice(atm_ids),
            code,
            description,
            severity,
            random_date()
        ))

    # 4. Generate 200 maintenance records
    for _ in range(200):

        cursor.execute("""
            INSERT INTO maintenance
            (atm_id, service_date, technician, description)
            VALUES (?, ?, ?, ?)
        """, (
            random.choice(atm_ids),
            random_date(180),
            random.choice(technicians),
            random.choice(maintenance_types)
        ))

    # 5. Generate 50 service tickets
    for _ in range(50):

        code, description, severity = random.choice(
            error_types
        )

        cursor.execute("""
            INSERT INTO service_tickets
            (atm_id, issue, priority, status, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            random.choice(atm_ids),
            description,
            severity,
            random.choice([
                "Open", "In Progress", "Resolved"
            ]),
            random_date(30)
        ))

    conn.commit()

    # Display database summary
    print("\n--- Dataset Summary ---")

    for table in [
        "atms",
        "error_logs",
        "maintenance",
        "service_tickets"
    ]:
        count = cursor.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        print(f"{table}: {count}")

    conn.close()

    print("\nSynthetic dataset generated successfully!")


if __name__ == "__main__":
    generate_data()