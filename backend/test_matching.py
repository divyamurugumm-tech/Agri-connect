"""
Backend tests for Haversine calculation, AI matching engine, and FastAPI endpoints.
"""
import os
import tempfile
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from geopy.distance import geodesic, great_circle

# Point to a temp DB before importing main
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["AGRILINK_DB_PATH"] = _tmp_db.name

from main import app, init_db  # noqa: E402
from matching import (  # noqa: E402
    haversine_km,
    match_listing_to_buyers,
    match_requirement,
    run_predefined_tests,
)


def test_haversine_zero_and_symmetry():
    assert haversine_km(13.1143, 80.0970, 13.1143, 80.0970) == pytest.approx(0.0, abs=1e-6)
    d1 = haversine_km(13.1143, 80.0970, 12.9165, 79.1325)
    d2 = haversine_km(12.9165, 79.1325, 13.1143, 80.0970)
    assert d1 == pytest.approx(d2, rel=1e-9)


def test_haversine_matches_geopy():
    avadi = (13.1143, 80.0970)
    vellore = (12.9165, 79.1325)
    ours = haversine_km(*avadi, *vellore)
    gc = great_circle(avadi, vellore).km
    gd = geodesic(avadi, vellore).km
    assert abs(ours - gc) / gc < 0.001
    assert abs(ours - gd) / gd < 0.005


def test_matching_individual_and_bulk():
    today = date.today()
    d_str = today.isoformat()
    need_str = (today + timedelta(days=5)).isoformat()

    req = {
        "id": 1,
        "buyer_id": 2,
        "product_name": "Tomato",
        "required_qty_kg": 100,
        "needed_by_date": need_str,
        "max_price": 40,
        "max_distance_km": 30,
        "latitude": 13.1143,
        "longitude": 80.0970,
    }
    listings = [
        {
            "id": 10,
            "farmer_id": 1,
            "farmer_name": "Farmer A",
            "village_city": "Avadi",
            "latitude": 13.1150,
            "longitude": 80.0990,
            "product_name": "Tomato",
            "quantity_kg": 40,
            "price_per_kg": 25,
            "available_date": d_str,
        },
        {
            "id": 11,
            "farmer_id": 2,
            "farmer_name": "Farmer B",
            "village_city": "Thiruninravur",
            "latitude": 13.1180,
            "longitude": 80.0250,
            "product_name": "Tomato",
            "quantity_kg": 35,
            "price_per_kg": 26,
            "available_date": d_str,
        },
        {
            "id": 12,
            "farmer_id": 3,
            "farmer_name": "Farmer C",
            "village_city": "Poonamallee",
            "latitude": 13.0473,
            "longitude": 80.0945,
            "product_name": "Tomato",
            "quantity_kg": 50,
            "price_per_kg": 28,
            "available_date": d_str,
        },
        {
            "id": 13,
            "farmer_id": 4,
            "farmer_name": "Far Farmer",
            "village_city": "Vellore",
            "latitude": 12.9165,
            "longitude": 79.1325,
            "product_name": "Tomato",
            "quantity_kg": 200,
            "price_per_kg": 20,
            "available_date": d_str,
        },
    ]

    indiv = match_requirement(req, listings, mode="individual", today=today)
    assert len(indiv["matches"]) == 0
    assert indiv["bulk_recommended"] is True

    bulk = match_requirement(req, listings, mode="bulk", today=today)
    plan = bulk["bulk_plan"]
    assert plan is not None
    assert plan["fulfillment_pct"] == 100.0
    assert plan["total_allocated_kg"] == 100.0
    assert plan["farmer_count"] == 3


def test_predefined_scenarios_pass():
    results = run_predefined_tests()
    assert len(results) == 4
    assert all(r["passed"] for r in results)


def test_alternative_buyer_discovery():
    today = date.today()
    listing = {
        "id": 1,
        "farmer_id": 1,
        "product_name": "Rice",
        "quantity_kg": 150,
        "price_per_kg": 50,
        "available_date": today.isoformat(),
        "latitude": 13.1143,
        "longitude": 80.0970,
    }
    reqs = [
        {
            "id": 5,
            "buyer_id": 2,
            "buyer_name": "Nearby Shop",
            "product_name": "Rice",
            "required_qty_kg": 100,
            "needed_by_date": (today + timedelta(days=3)).isoformat(),
            "max_price": 55,
            "max_distance_km": 25,
            "latitude": 13.1180,
            "longitude": 80.0250,
            "status": "Open",
        }
    ]
    buyers = match_listing_to_buyers(listing, reqs, today=today)
    assert len(buyers) == 1
    assert buyers[0]["can_cover_pct"] == 100.0


def test_full_api_e2e_flow():
    init_db()
    with TestClient(app) as client:
        # Login seeded farmer1 and buyer1
        f_login = client.post("/login", json={"username": "farmer1", "password": "farmer123"})
        assert f_login.status_code == 200
        f_token = f_login.json()["token"]

        b_login = client.post("/login", json={"username": "buyer1", "password": "buyer123"})
        assert b_login.status_code == 200
        b_token = b_login.json()["token"]

        # Farmer creates a new listing
        today_str = date.today().isoformat()
        lst_res = client.post(
            "/listings",
            headers={"Authorization": f"Bearer {f_token}"},
            json={
                "product_name": "Carrot",
                "quantity_kg": 120,
                "price_per_kg": 40,
                "available_date": today_str,
            },
        )
        assert lst_res.status_code == 200
        listing_id = lst_res.json()["id"]

        # Buyer posts a matching requirement
        req_res = client.post(
            "/requirements",
            headers={"Authorization": f"Bearer {b_token}"},
            json={
                "product_name": "Carrot",
                "required_qty_kg": 50,
                "needed_by_date": (date.today() + timedelta(days=3)).isoformat(),
                "max_price": 45,
                "max_distance_km": 25,
            },
        )
        assert req_res.status_code == 200
        req_id = req_res.json()["id"]

        # Individual match
        match_res = client.get(f"/match/{req_id}?mode=individual")
        assert match_res.status_code == 200
        matches = match_res.json()["matches"]
        assert any(m["listing_id"] == listing_id for m in matches)

        # Place order
        order_res = client.post(
            "/orders",
            headers={"Authorization": f"Bearer {b_token}"},
            json={"requirement_id": req_id, "listing_id": listing_id, "quantity_kg": 50},
        )
        assert order_res.status_code == 200
        order_id = order_res.json()["orders"][0]["id"]

        # Farmer accepts order -> deducts 50 kg from 120 kg => 70 kg
        acc_res = client.patch(
            f"/orders/{order_id}/status",
            headers={"Authorization": f"Bearer {f_token}"},
            json={"status": "Accepted"},
        )
        assert acc_res.status_code == 200
        assert acc_res.json()["status"] == "Accepted"

        listings_after = client.get("/listings", headers={"Authorization": f"Bearer {f_token}"}, params={"mine": "true"})
        updated = [l for l in listings_after.json() if l["id"] == listing_id][0]
        assert updated["quantity_kg"] == 70.0

        # Metrics & test cases
        m_res = client.get("/metrics")
        assert m_res.status_code == 200
        assert m_res.json()["location_accuracy_pct"] > 99.0

        t_res = client.post("/metrics/run-tests")
        assert t_res.status_code == 200
        assert t_res.json()["all_passed"] is True
