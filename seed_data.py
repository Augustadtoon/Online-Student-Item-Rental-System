"""
seed_data.py
------------
Populates the database with realistic sample school equipment if not already present.
Run with: py -3.11 seed_data.py
"""

from backend.database import get_connection

def seed():
    conn = get_connection()
    sample_items = [
        ("Dell Latitude Laptop 14-inch", "Electronics", "Intel Core i5, 16GB RAM for student research and presentations", 10, 10, 100),
        ("Epson LCD Multimedia Projector", "Audio/Visual", "3500 Lumens HDMI Projector with power cord and VGA cable", 5, 5, 100),
        ("Olympus Binocular Microscope CX23", "Laboratory Equipment", "Biological compound microscope with 4x, 10x, 40x, 100x objectives", 8, 8, 100),
        ("Spalding Official Basketball", "Sports Equipment", "Size 7 indoor/outdoor composite leather basketball", 12, 12, 100),
        ("Mikasa V200W Volleyball", "Sports Equipment", "Official competition standard 18-panel volleyball", 10, 10, 100),
        ("Yamaha Portable PA Speaker System", "Audio/Visual", "StagePas 400BT portable sound system with 2 wireless microphones", 3, 3, 100),
        ("Digital Vernier Caliper (Stainless Steel)", "Laboratory Equipment", "0-150mm precision measurement tool with LCD display", 15, 15, 100),
        ("Arduino Starter Kit with UNO R3", "Electronics", "Includes breadboard, jumper wires, sensors, and resistors for robotics", 14, 14, 100),
    ]

    added = 0
    updated = 0
    for name, cat, desc, tot, avail, price in sample_items:
        existing = conn.execute(
            "SELECT rental_price_per_day FROM items WHERE item_name = ?", (name,)
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO items (item_name, category, description, total_quantity, available_quantity, rental_price_per_day) VALUES (?, ?, ?, ?, ?, ?)",
                (name, cat, desc, tot, avail, price)
            )
            added += 1
        elif existing[0] <= 0:
            conn.execute(
                "UPDATE items SET rental_price_per_day = ? WHERE item_name = ?",
                (price, name),
            )
            updated += 1

    conn.commit()
    conn.close()
    print(f"Added {added} sample equipment items and set rates for {updated} existing items.")

if __name__ == "__main__":
    seed()
