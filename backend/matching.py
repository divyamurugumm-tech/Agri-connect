"""
AI-Assisted Farmer-Buyer Matching Engine & Haversine Distance Calculator.
"""
from __future__ import annotations

import math
from datetime import date, datetime
from typing import Any, Dict, List, Optional

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate the great-circle distance in kilometers between two GPS points
    using the Haversine formula implemented from scratch.
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


def _parse_date(value: str) -> date:
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


def score_candidate(
    listing: Dict[str, Any],
    requirement: Dict[str, Any],
    distance_km: float,
    today: Optional[date] = None,
) -> Optional[Dict[str, Any]]:
    """
    Compute weighted score (0-100) for a (listing, requirement) pair:
      - Distance score:     40%
      - Quantity-fit score: 30%
      - Availability score: 20%
      - Price score:        10%
    Returns None if hard constraints (product, date, max_distance, max_price, stock) fail.
    """
    if today is None:
        today = date.today()

    if float(listing.get("quantity_kg", 0)) <= 0:
        return None

    if listing["product_name"].strip().lower() != requirement["product_name"].strip().lower():
        return None

    max_dist = float(requirement.get("max_distance_km") or 50.0)
    if max_dist <= 0:
        max_dist = 50.0
    if distance_km > max_dist:
        return None

    avail_date = _parse_date(listing["available_date"])
    needed_date = _parse_date(requirement["needed_by_date"])
    if avail_date > needed_date:
        return None

    price = float(listing["price_per_kg"])
    max_price = requirement.get("max_price")
    if max_price is not None and float(max_price) > 0 and price > float(max_price):
        return None

    # 1. Distance score (40%)
    distance_score = max(0.0, 1.0 - (distance_km / max_dist)) * 40.0

    # 2. Quantity-fit score (30%)
    req_qty = max(float(requirement["required_qty_kg"]), 0.01)
    avail_qty = float(listing["quantity_kg"])
    if avail_qty >= req_qty:
        # Full coverage; slight bonus for closer quantity fit
        quantity_score = (0.8 + 0.2 * (req_qty / avail_qty)) * 30.0
        cov_pct = 100.0
    else:
        cov_pct = (avail_qty / req_qty) * 100.0
        quantity_score = (avail_qty / req_qty) * 30.0

    # 3. Availability score (20%)
    if avail_date <= today:
        availability_score = 20.0
        avail_text = "available now"
    else:
        days_wait = (avail_date - today).days
        span = max((needed_date - today).days, 1)
        availability_score = max(10.0, 20.0 - 8.0 * (days_wait / span))
        avail_text = f"available {listing['available_date']}"

    # 4. Price score (10%)
    if max_price is not None and float(max_price) > 0:
        mp = float(max_price)
        price_score = (0.5 + 0.5 * max(0.0, 1.0 - (price / mp))) * 10.0
    else:
        # Without max_price, reward competitive pricing smoothly
        price_score = max(4.0, 10.0 - min(price / 25.0, 6.0))

    total_score = round(
        min(100.0, distance_score + quantity_score + availability_score + price_score),
        1,
    )

    why = (
        f"{distance_km:.1f} km away, covers {cov_pct:.0f}% of the requirement "
        f"({avail_qty:.0f} kg available), {avail_text}, ₹{price:.0f}/kg"
    )

    return {
        "listing_id": listing["id"],
        "farmer_id": listing["farmer_id"],
        "farmer_name": listing.get("farmer_name", f"Farmer #{listing['farmer_id']}"),
        "farmer_phone": listing.get("farmer_phone", ""),
        "farmer_location": listing.get("village_city", ""),
        "farmer_lat": float(listing["latitude"]),
        "farmer_lon": float(listing["longitude"]),
        "product_name": listing["product_name"],
        "available_qty_kg": round(avail_qty, 2),
        "price_per_kg": round(price, 2),
        "available_date": listing["available_date"],
        "distance_km": round(distance_km, 2),
        "coverage_pct": round(cov_pct, 1),
        "score": total_score,
        "score_breakdown": {
            "distance": round(distance_score, 1),
            "quantity": round(quantity_score, 1),
            "availability": round(availability_score, 1),
            "price": round(price_score, 1),
        },
        "explanation": why,
    }


def match_requirement(
    requirement: Dict[str, Any],
    listings: List[Dict[str, Any]],
    mode: str = "individual",
    today: Optional[date] = None,
) -> Dict[str, Any]:
    """
    Run AI-assisted matching for a buyer requirement in 'individual' or 'bulk' mode.
    """
    mode = (mode or "individual").lower()
    if mode not in ("individual", "bulk"):
        mode = "individual"

    b_lat = float(requirement["latitude"])
    b_lon = float(requirement["longitude"])
    req_qty = float(requirement["required_qty_kg"])

    scored_all: List[Dict[str, Any]] = []
    for lst in listings:
        dist = haversine_km(b_lat, b_lon, float(lst["latitude"]), float(lst["longitude"]))
        candidate = score_candidate(lst, requirement, dist, today=today)
        if candidate is not None:
            scored_all.append(candidate)

    # Sort descending by score, then ascending by distance
    scored_all.sort(key=lambda x: (-x["score"], x["distance_km"]))

    individual_matches = [m for m in scored_all if m["available_qty_kg"] >= req_qty]

    if mode == "individual":
        return {
            "requirement": requirement,
            "mode": "individual",
            "matches": individual_matches,
            "individual_count": len(individual_matches),
            "eligible_partial_count": len(scored_all),
            "bulk_recommended": len(individual_matches) == 0 and len(scored_all) > 0,
            "bulk_plan": None,
        }

    # BULK MODE: Greedily accumulate highest-scoring nearby farmers
    allocations: List[Dict[str, Any]] = []
    remaining = req_qty
    total_allocated = 0.0
    weighted_dist_sum = 0.0
    total_cost = 0.0

    for cand in scored_all:
        if remaining <= 0:
            break
        take = min(cand["available_qty_kg"], remaining)
        if take <= 0:
            continue
        alloc_entry = dict(cand)
        alloc_entry["allocated_kg"] = round(take, 2)
        alloc_entry["subtotal"] = round(take * cand["price_per_kg"], 2)
        alloc_entry["explanation"] = (
            f"Supplies {take:.0f} kg ({cand['distance_km']:.1f} km away, "
            f"₹{cand['price_per_kg']:.0f}/kg, score {cand['score']})"
        )
        allocations.append(alloc_entry)
        remaining -= take
        total_allocated += take
        weighted_dist_sum += cand["distance_km"] * take
        total_cost += take * cand["price_per_kg"]

    fulfillment_pct = round(min(100.0, (total_allocated / max(req_qty, 0.01)) * 100.0), 1)
    avg_distance_km = (
        round(sum(a["distance_km"] for a in allocations) / len(allocations), 2)
        if allocations
        else 0.0
    )
    weighted_avg_distance_km = (
        round(weighted_dist_sum / total_allocated, 2) if total_allocated > 0 else 0.0
    )
    breakdown_parts = [f"{a['farmer_name']} {a['allocated_kg']:.0f}kg" for a in allocations]
    breakdown_text = (
        " + ".join(breakdown_parts) + f" = {total_allocated:.0f}kg"
        if allocations
        else "No eligible farmers found within range"
    )

    bulk_plan = {
        "allocations": allocations,
        "farmer_count": len(allocations),
        "total_allocated_kg": round(total_allocated, 2),
        "required_qty_kg": round(req_qty, 2),
        "fulfillment_pct": fulfillment_pct,
        "avg_distance_km": avg_distance_km,
        "weighted_avg_distance_km": weighted_avg_distance_km,
        "total_cost": round(total_cost, 2),
        "breakdown_text": breakdown_text,
    }

    return {
        "requirement": requirement,
        "mode": "bulk",
        "matches": allocations,
        "individual_count": len(individual_matches),
        "eligible_partial_count": len(scored_all),
        "bulk_recommended": True,
        "bulk_plan": bulk_plan,
    }


def match_listing_to_buyers(
    listing: Dict[str, Any],
    requirements: List[Dict[str, Any]],
    today: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """
    Alternative buyer discovery: given a farmer's unsold listing,
    find nearby open buyer requirements ranked by match score.
    """
    if today is None:
        today = date.today()

    f_lat = float(listing["latitude"])
    f_lon = float(listing["longitude"])
    avail_qty = float(listing["quantity_kg"])
    results: List[Dict[str, Any]] = []

    for req in requirements:
        if req.get("status", "Open") not in ("Open", "Partially Fulfilled"):
            continue
        dist = haversine_km(f_lat, f_lon, float(req["latitude"]), float(req["longitude"]))
        scored = score_candidate(listing, req, dist, today=today)
        if scored is None:
            continue

        req_qty = float(req["required_qty_kg"])
        can_cover_pct = min(100.0, (avail_qty / max(req_qty, 0.01)) * 100.0)
        budget_txt = f"budget ₹{req['max_price']:.0f}/kg" if req.get("max_price") else "flexible budget"
        explanation = (
            f"{dist:.1f} km away, needs {req_qty:.0f} kg "
            f"(your stock covers {can_cover_pct:.0f}%), "
            f"needed by {req['needed_by_date']}, {budget_txt}"
        )

        results.append(
            {
                "requirement_id": req["id"],
                "buyer_id": req["buyer_id"],
                "buyer_name": req.get("buyer_name", f"Buyer #{req['buyer_id']}"),
                "buyer_phone": req.get("buyer_phone", ""),
                "buyer_location": req.get("village_city", ""),
                "buyer_lat": float(req["latitude"]),
                "buyer_lon": float(req["longitude"]),
                "product_name": req["product_name"],
                "required_qty_kg": round(req_qty, 2),
                "needed_by_date": req["needed_by_date"],
                "max_price": req.get("max_price"),
                "max_distance_km": req.get("max_distance_km"),
                "distance_km": round(dist, 2),
                "can_cover_pct": round(can_cover_pct, 1),
                "score": scored["score"],
                "explanation": explanation,
            }
        )

    results.sort(key=lambda x: (-x["score"], x["distance_km"]))
    return results


def run_predefined_tests() -> List[Dict[str, Any]]:
    """
    Execute the 4 predefined matching scenarios and return pass/fail results.
    """
    today = date.today()
    today_str = today.isoformat()
    next_week = (today.fromordinal(today.toordinal() + 5)).isoformat()

    # Scenario 1: Nearby match
    req1 = {
        "id": 9001,
        "buyer_id": 1,
        "product_name": "Tomato",
        "required_qty_kg": 50,
        "needed_by_date": next_week,
        "max_price": 40,
        "max_distance_km": 30,
        "latitude": 13.1143,   # Avadi
        "longitude": 80.0970,
    }
    listings1 = [
        {
            "id": 1,
            "farmer_id": 10,
            "farmer_name": "Nearby Farmer (Thiruninravur)",
            "village_city": "Thiruninravur",
            "latitude": 13.1180,
            "longitude": 80.0250,  # ~7.8 km
            "product_name": "Tomato",
            "quantity_kg": 80,
            "price_per_kg": 28,
            "available_date": today_str,
        },
        {
            "id": 2,
            "farmer_id": 11,
            "farmer_name": "Farther Farmer (Chengalpattu)",
            "village_city": "Chengalpattu",
            "latitude": 12.6819,
            "longitude": 79.9888,  # ~49 km (outside 30km)
            "product_name": "Tomato",
            "quantity_kg": 120,
            "price_per_kg": 25,
            "available_date": today_str,
        },
    ]
    res1 = match_requirement(req1, listings1, mode="individual", today=today)
    pass1 = (
        len(res1["matches"]) == 1
        and res1["matches"][0]["farmer_id"] == 10
        and res1["matches"][0]["distance_km"] < 15
    )

    # Scenario 2: Distant match filtered out
    req2 = {
        "id": 9002,
        "buyer_id": 1,
        "product_name": "Onion",
        "required_qty_kg": 40,
        "needed_by_date": next_week,
        "max_price": 50,
        "max_distance_km": 20,
        "latitude": 13.1143,  # Avadi
        "longitude": 80.0970,
    }
    listings2 = [
        {
            "id": 3,
            "farmer_id": 12,
            "farmer_name": "Vellore Farmer",
            "village_city": "Vellore",
            "latitude": 12.9165,
            "longitude": 79.1325,  # ~106 km
            "product_name": "Onion",
            "quantity_kg": 200,
            "price_per_kg": 30,
            "available_date": today_str,
        }
    ]
    res2 = match_requirement(req2, listings2, mode="individual", today=today)
    dist_vellore = haversine_km(13.1143, 80.0970, 12.9165, 79.1325)
    pass2 = len(res2["matches"]) == 0 and dist_vellore > 20

    # Scenario 3: Insufficient individual quantity
    req3 = {
        "id": 9003,
        "buyer_id": 1,
        "product_name": "Rice",
        "required_qty_kg": 200,
        "needed_by_date": next_week,
        "max_price": 70,
        "max_distance_km": 40,
        "latitude": 13.1143,
        "longitude": 80.0970,
    }
    listings3 = [
        {
            "id": 4,
            "farmer_id": 13,
            "farmer_name": "Farmer A",
            "village_city": "Poonamallee",
            "latitude": 13.0473,
            "longitude": 80.0945,
            "product_name": "Rice",
            "quantity_kg": 80,
            "price_per_kg": 55,
            "available_date": today_str,
        },
        {
            "id": 5,
            "farmer_id": 14,
            "farmer_name": "Farmer B",
            "village_city": "Ambattur",
            "latitude": 13.1143,
            "longitude": 80.1548,
            "product_name": "Rice",
            "quantity_kg": 90,
            "price_per_kg": 58,
            "available_date": today_str,
        },
    ]
    res3 = match_requirement(req3, listings3, mode="individual", today=today)
    pass3 = len(res3["matches"]) == 0 and res3["bulk_recommended"] is True

    # Scenario 4: Bulk fulfilment
    listings4 = listings3 + [
        {
            "id": 6,
            "farmer_id": 15,
            "farmer_name": "Farmer C",
            "village_city": "Tiruvallur",
            "latitude": 13.1438,
            "longitude": 79.9089,
            "product_name": "Rice",
            "quantity_kg": 70,
            "price_per_kg": 52,
            "available_date": today_str,
        }
    ]
    res4 = match_requirement(req3, listings4, mode="bulk", today=today)
    plan4 = res4["bulk_plan"]
    pass4 = (
        plan4 is not None
        and plan4["fulfillment_pct"] == 100.0
        and plan4["total_allocated_kg"] == 200.0
        and plan4["farmer_count"] == 3
    )

    return [
        {
            "id": 1,
            "name": "Nearby Match",
            "passed": pass1,
            "details": (
                f"Matched {res1['matches'][0]['farmer_name']} at "
                f"{res1['matches'][0]['distance_km']} km (score {res1['matches'][0]['score']})"
                if res1["matches"]
                else "No match returned"
            ),
        },
        {
            "id": 2,
            "name": "Distant Match Filtering",
            "passed": pass2,
            "details": (
                f"Vellore ({dist_vellore:.1f} km) correctly excluded by 20 km max distance filter"
            ),
        },
        {
            "id": 3,
            "name": "Insufficient Individual Quantity",
            "passed": pass3,
            "details": (
                f"0 single farmers cover 200 kg; bulk_recommended={res3['bulk_recommended']}"
            ),
        },
        {
            "id": 4,
            "name": "Bulk Fulfilment",
            "passed": pass4,
            "details": (
                f"{plan4['breakdown_text']} ({plan4['fulfillment_pct']}% fulfilled, "
                f"avg {plan4['avg_distance_km']} km)"
                if plan4
                else "No bulk plan generated"
            ),
        },
    ]
