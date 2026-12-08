"""
Initial SQLite database seeding for AGRI-LINK (Chennai / Tamil Nadu dataset).
Runs automatically on startup if the users table is empty.
"""
from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Callable


def seed_database(conn: sqlite3.Connection, hash_password: Callable[[str], str]) -> None:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] > 0:
        return

    today = date.today()
    d0 = today.isoformat()
    d2 = (today + timedelta(days=2)).isoformat()
    d4 = (today + timedelta(days=4)).isoformat()
    d6 = (today + timedelta(days=6)).isoformat()
    d10 = (today + timedelta(days=10)).isoformat()

    # 12 Farmers around Chennai / Tamil Nadu
    farmers = [
        ("farmer1", "Ravi Kumar", "9840100001", "farmer", "Avadi", 13.1143, 80.0970, "farmer123"),
        ("farmer2", "Selvam Murugan", "9840100002", "farmer", "Thiruninravur", 13.1180, 80.0250, "farmer123"),
        ("farmer3", "Priya Sundaram", "9840100003", "farmer", "Poonamallee", 13.0473, 80.0945, "farmer123"),
        ("farmer4", "Karthik Rajan", "9840100004", "farmer", "Tiruvallur", 13.1438, 79.9089, "farmer123"),
        ("farmer5", "Lakshmi Narayanan", "9840100005", "farmer", "Ambattur", 13.1143, 80.1548, "farmer123"),
        ("farmer6", "Anand Velu", "9840100006", "farmer", "Red Hills", 13.1865, 80.1856, "farmer123"),
        ("farmer7", "Meena Devi", "9840100007", "farmer", "Sriperumbudur", 12.9675, 79.9419, "farmer123"),
        ("farmer8", "Suresh Babu", "9840100008", "farmer", "Tambaram", 12.9249, 80.1000, "farmer123"),
        ("farmer9", "Deepa Krishnan", "9840100009", "farmer", "Kanchipuram", 12.8342, 79.7036, "farmer123"),
        ("farmer10", "Vignesh Palani", "9840100010", "farmer", "Chengalpattu", 12.6819, 79.9888, "farmer123"),
        ("farmer11", "Senthil Nathan", "9840100011", "farmer", "Arakkonam", 13.0844, 79.6704, "farmer123"),
        ("farmer12", "Kavitha Mohan", "9840100012", "farmer", "Vellore", 12.9165, 79.1325, "farmer123"),
    ]

    # 6 Buyers (supermarket, wholesaler, hotel, retailer)
    buyers = [
        ("buyer1", "Avadi Fresh Supermarket", "9840200001", "buyer", "Avadi", 13.1160, 80.1020, "buyer123"),
        ("buyer2", "Ambattur Agro Wholesalers", "9840200002", "buyer", "Ambattur", 13.1120, 80.1600, "buyer123"),
        ("buyer3", "Sri Murugan Hotel", "9840200003", "buyer", "Poonamallee", 13.0500, 80.0980, "buyer123"),
        ("buyer4", "Tiruvallur Daily Retailer", "9840200004", "buyer", "Tiruvallur", 13.1410, 79.9140, "buyer123"),
        ("buyer5", "Kanchi Mart Supermarket", "9840200005", "buyer", "Kanchipuram", 12.8370, 79.7080, "buyer123"),
        ("buyer6", "Vellore Spice Wholesalers", "9840200006", "buyer", "Vellore", 12.9200, 79.1360, "buyer123"),
    ]

    farmer_ids = []
    for uname, name, phone, role, loc, lat, lon, pwd in farmers:
        cur.execute(
            """
            INSERT INTO users (username, name, phone, role, village_city, latitude, longitude, password_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uname, name, phone, role, loc, lat, lon, hash_password(pwd)),
        )
        farmer_ids.append(cur.lastrowid)

    buyer_ids = []
    for uname, name, phone, role, loc, lat, lon, pwd in buyers:
        cur.execute(
            """
            INSERT INTO users (username, name, phone, role, village_city, latitude, longitude, password_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uname, name, phone, role, loc, lat, lon, hash_password(pwd)),
        )
        buyer_ids.append(cur.lastrowid)

    # 2-3 listings per farmer across all 10 crops (20-500 kg)
    listings_spec = [
        # farmer1 (Avadi)
        (0, "Tomato", 140, 26, d0),
        (0, "Onion", 220, 34, d0),
        (0, "Brinjal", 65, 32, d2),
        # farmer2 (Thiruninravur)
        (1, "Tomato", 180, 24, d0),
        (1, "Onion", 260, 32, d0),
        (1, "Rice", 450, 52, d2),
        # farmer3 (Poonamallee)
        (2, "Tomato", 95, 28, d0),
        (2, "Banana", 150, 38, d0),
        (2, "Carrot", 80, 44, d2),
        # farmer4 (Tiruvallur)
        (3, "Onion", 280, 31, d0),
        (3, "Rice", 500, 50, d0),
        (3, "Groundnut", 160, 82, d4),
        # farmer5 (Ambattur)
        (4, "Potato", 200, 29, d0),
        (4, "Brinjal", 90, 30, d0),
        (4, "Chilli", 45, 95, d2),
        # farmer6 (Red Hills)
        (5, "Rice", 480, 54, d0),
        (5, "Coconut", 320, 25, d0),
        # farmer7 (Sriperumbudur)
        (6, "Tomato", 240, 25, d0),
        (6, "Potato", 170, 27, d2),
        (6, "Carrot", 110, 42, d0),
        # farmer8 (Tambaram)
        (7, "Banana", 210, 36, d0),
        (7, "Coconut", 180, 24, d2),
        # farmer9 (Kanchipuram)
        (8, "Rice", 500, 49, d0),
        (8, "Groundnut", 260, 78, d0),
        (8, "Chilli", 75, 88, d2),
        # farmer10 (Chengalpattu)
        (9, "Banana", 300, 35, d0),
        (9, "Coconut", 350, 22, d0),
        (9, "Brinjal", 120, 28, d0),
        # farmer11 (Arakkonam)
        (10, "Groundnut", 320, 76, d0),
        (10, "Onion", 190, 30, d2),
        # farmer12 (Vellore)
        (11, "Chilli", 140, 85, d0),
        (11, "Potato", 260, 26, d0),
        (11, "Carrot", 130, 40, d2),
    ]

    listing_ids = []
    for f_idx, prod, qty, price, avail in listings_spec:
        fid = farmer_ids[f_idx]
        cur.execute("SELECT village_city, latitude, longitude FROM users WHERE id = ?", (fid,))
        loc, lat, lon = cur.fetchone()
        cur.execute(
            """
            INSERT INTO listings (farmer_id, product_name, quantity_kg, price_per_kg, available_date, village_city, latitude, longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (fid, prod, qty, price, avail, loc, lat, lon),
        )
        listing_ids.append(cur.lastrowid)

    # Buyer requirements (1-2 per buyer)
    reqs_spec = [
        # buyer1 (Avadi Fresh Supermarket) - 1 individual-friendly, 1 bulk-triggering!
        (0, "Tomato", 80, d4, 32, 35),
        (0, "Onion", 650, d6, 38, 45),
        # buyer2 (Ambattur Agro Wholesalers)
        (1, "Rice", 900, d10, 56, 60),
        (1, "Potato", 150, d6, 32, 40),
        # buyer3 (Sri Murugan Hotel)
        (2, "Brinjal", 60, d4, 35, 30),
        (2, "Carrot", 70, d4, 48, 35),
        # buyer4 (Tiruvallur Daily Retailer)
        (3, "Banana", 120, d4, 42, 40),
        (3, "Coconut", 150, d6, 28, 45),
        # buyer5 (Kanchi Mart Supermarket)
        (4, "Groundnut", 180, d6, 85, 45),
        # buyer6 (Vellore Spice Wholesalers)
        (5, "Chilli", 100, d6, 95, 40),
    ]

    req_ids = []
    for b_idx, prod, qty, needed, max_p, max_d in reqs_spec:
        bid = buyer_ids[b_idx]
        cur.execute("SELECT village_city, latitude, longitude FROM users WHERE id = ?", (bid,))
        loc, lat, lon = cur.fetchone()
        cur.execute(
            """
            INSERT INTO requirements (buyer_id, product_name, required_qty_kg, needed_by_date, max_price, max_distance_km, village_city, latitude, longitude, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open')
            """,
            (bid, prod, qty, needed, max_p, max_d, loc, lat, lon),
        )
        req_ids.append(cur.lastrowid)

    # Seed 3 initial orders so Orders, Map lines, and Metrics look alive right away
    sample_orders = [
        # Delivered order: buyer1 <- farmer2 (Tomato 50kg, Thiruninravur -> Avadi)
        (req_ids[0], listing_ids[3], buyer_ids[0], farmer_ids[1], None, "Tomato", 50, 24, 1200, "Delivered", 7.8),
        # Accepted order: buyer3 <- farmer5 (Brinjal 40kg, Ambattur -> Poonamallee)
        (req_ids[4], listing_ids[13], buyer_ids[2], farmer_ids[4], None, "Brinjal", 40, 30, 1200, "Accepted", 9.9),
        # Pending order: buyer1 <- farmer1 (Brinjal 30kg, Avadi -> Avadi)
        (req_ids[4], listing_ids[2], buyer_ids[0], farmer_ids[0], None, "Brinjal", 30, 32, 960, "Pending", 0.6),
    ]
    for r_id, l_id, b_id, f_id, bulk_id, prod, qty, price, total, status, dist in sample_orders:
        cur.execute(
            """
            INSERT INTO orders (requirement_id, listing_id, buyer_id, farmer_id, bulk_order_id, product_name, quantity_kg, price_per_kg, total_price, status, distance_km)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (r_id, l_id, b_id, f_id, bulk_id, prod, qty, price, total, status, dist),
        )

    conn.commit()
