"""
seed_data.py
------------
Populates the database with realistic sample school equipment if not already present.
Run with: py -3.11 seed_data.py
"""

from backend.database import get_connection, initialize_database


def seed():
    initialize_database()
    conn = get_connection()

    sample_categories = [
        "Audio Equipment",
        "Computer Equipment",
        "Classroom Equipment",
        "Office Equipment",
        "Sports Equipment",
        "Event Equipment",
    ]
    for category_name in sample_categories:
        conn.execute(
            "INSERT OR IGNORE INTO categories (name) VALUES (?)",
            (category_name,),
        )

    sample_items = [
        ("Projector", "Classroom Equipment", "LCD Multimedia Projector with power cord for classroom presentations", 5, 5, 0),
        ("Microphone", "Audio Equipment", "Wireless handheld microphone for assemblies and events", 6, 6, 0),
        ("Speaker", "Audio Equipment", "Portable PA speaker system for school programs and classrooms", 4, 4, 0),
        ("Extension Cord", "Office Equipment", "Heavy-duty 10-meter multi-outlet extension cord", 12, 12, 0),
        ("HDMI Cable", "Computer Equipment", "3-meter high-speed HDMI display cable", 10, 10, 0),
        ("Laptop", "Computer Equipment", "School laptop for presentations, research, and class activities", 8, 8, 0),
        ("Electric Fan", "Classroom Equipment", "Stand electric fan for classrooms and school events", 10, 10, 0),
        ("Monoblock Chair", "Event Equipment", "Stackable plastic monoblock chair for school events and meetings", 40, 40, 0),
        ("Dell Latitude Laptop 14-inch", "Computer Equipment", "Intel Core i5, 16GB RAM for student research and presentations", 10, 10, 0),
        ("Epson LCD Multimedia Projector", "Classroom Equipment", "3500 Lumens HDMI Projector with power cord and VGA cable", 5, 5, 0),
        ("Olympus Binocular Microscope CX23", "Classroom Equipment", "Biological compound microscope with 4x, 10x, 40x, 100x objectives", 8, 8, 0),
        ("Spalding Official Basketball", "Sports Equipment", "Size 7 indoor/outdoor composite leather basketball", 12, 12, 0),
        ("Mikasa V200W Volleyball", "Sports Equipment", "Official competition standard 18-panel volleyball", 10, 10, 0),
        ("Yamaha Portable PA Speaker System", "Audio Equipment", "StagePas 400BT portable sound system with 2 wireless microphones", 3, 3, 0),
    ]

    added = 0
    for name, cat, desc, tot, avail, price in sample_items:
        existing = conn.execute(
            "SELECT item_id FROM items WHERE item_name = ?", (name,)
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO items (item_name, category, description, total_quantity, available_quantity, rental_price_per_day) VALUES (?, ?, ?, ?, ?, ?)",
                (name, cat, desc, tot, avail, price)
            )
            added += 1

    conn.commit()
    conn.close()
    print(f"Added {added} sample equipment item(s).")


if __name__ == "__main__":
    seed()
