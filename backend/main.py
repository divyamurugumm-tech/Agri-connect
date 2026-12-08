"""
AGRI-LINK: AI-Assisted Farmer-Buyer Matching Platform (SDG 2 - Zero Hunger)
FastAPI Backend with SQLite, Auth, Matching Engine, Orders, Map Data, and Metrics.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from geopy.distance import geodesic, great_circle
from pydantic import BaseModel, Field, field_validator

from matching import (
    haversine_km,
    match_listing_to_buyers,
    match_requirement,
    run_predefined_tests,
)
from seed import seed_database

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agrilink.db")
ALLOWED_ORDER_STATUSES = ["Pending", "Accepted", "Dispatched", "Delivered"]
VALID_TRANSITIONS = {
    "Pending": "Accepted",
    "Accepted": "Dispatched",
    "Dispatched": "Delivered",
}


def get_db_path() -> str:
    return os.environ.get("AGRILINK_DB_PATH", DEFAULT_DB_PATH)


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def init_db() -> None:
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('farmer', 'buyer')),
                village_city TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farmer_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                quantity_kg REAL NOT NULL,
                price_per_kg REAL NOT NULL,
                available_date TEXT NOT NULL,
                village_city TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (farmer_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS requirements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                buyer_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                required_qty_kg REAL NOT NULL,
                needed_by_date TEXT NOT NULL,
                max_price REAL,
                max_distance_km REAL NOT NULL DEFAULT 50,
                village_city TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (buyer_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requirement_id INTEGER,
                listing_id INTEGER,
                buyer_id INTEGER NOT NULL,
                farmer_id INTEGER NOT NULL,
                bulk_order_id TEXT,
                product_name TEXT NOT NULL,
                quantity_kg REAL NOT NULL,
                price_per_kg REAL NOT NULL,
                total_price REAL NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                distance_km REAL NOT NULL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (buyer_id) REFERENCES users(id),
                FOREIGN KEY (farmer_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS api_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT NOT NULL,
                method TEXT NOT NULL,
                duration_ms REAL NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.commit()
        seed_database(conn, hash_password)
    finally:
        conn.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="AGRI-LINK API",
    description="AI-Assisted Farmer-Buyer Matching Platform (SDG 2 - Zero Hunger)",
    version="1.0.0",
    lifespan=lifespan,
)

def _get_cors_origins() -> List[str]:
    origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    for env_key in ("FRONTEND_URL", "CORS_ORIGINS"):
        raw = os.environ.get(env_key, "")
        for item in raw.split(","):
            cleaned = item.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
    return origins


app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_cors_origins(),
    allow_origin_regex=r"https://.*\.onrender\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def record_response_time(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    path = request.url.path
    if not path.startswith("/docs") and not path.startswith("/openapi"):
        try:
            conn = get_conn()
            conn.execute(
                "INSERT INTO api_metrics (path, method, duration_ms) VALUES (?, ?, ?)",
                (path, request.method, round(elapsed_ms, 2)),
            )
            conn.commit()
            conn.close()
        except Exception:
            pass
    response.headers["X-Response-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


# ---------------- Pydantic Schemas ---------------- #


class RegisterRequest(BaseModel):
    username: Optional[str] = None
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=6, max_length=20)
    role: str = Field(..., pattern="^(farmer|buyer)$")
    village_city: str = Field(..., min_length=2, max_length=100)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    password: str = Field(..., min_length=4, max_length=100)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class ListingCreate(BaseModel):
    product_name: str = Field(..., min_length=2, max_length=60)
    quantity_kg: float = Field(..., gt=0)
    price_per_kg: float = Field(..., gt=0)
    available_date: str

    @field_validator("available_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        datetime.strptime(v[:10], "%Y-%m-%d")
        return v[:10]


class ListingUpdate(BaseModel):
    product_name: Optional[str] = Field(None, min_length=2, max_length=60)
    quantity_kg: Optional[float] = Field(None, ge=0)
    price_per_kg: Optional[float] = Field(None, gt=0)
    available_date: Optional[str] = None

    @field_validator("available_date")
    @classmethod
    def check_date(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            datetime.strptime(v[:10], "%Y-%m-%d")
            return v[:10]
        return v


class RequirementCreate(BaseModel):
    product_name: str = Field(..., min_length=2, max_length=60)
    required_qty_kg: float = Field(..., gt=0)
    needed_by_date: str
    max_price: Optional[float] = Field(None, gt=0)
    max_distance_km: float = Field(50.0, gt=0, le=1000)

    @field_validator("needed_by_date")
    @classmethod
    def check_date(cls, v: str) -> str:
        datetime.strptime(v[:10], "%Y-%m-%d")
        return v[:10]


class OrderItemInput(BaseModel):
    listing_id: int
    quantity_kg: float = Field(..., gt=0)


class OrderCreate(BaseModel):
    requirement_id: Optional[int] = None
    listing_id: Optional[int] = None
    quantity_kg: Optional[float] = Field(None, gt=0)
    items: Optional[List[OrderItemInput]] = None
    is_bulk: bool = False


class OrderStatusUpdate(BaseModel):
    status: str


# ---------------- Auth Helpers ---------------- #


def _user_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "name": row["name"],
        "phone": row["phone"],
        "role": row["role"],
        "village_city": row["village_city"],
        "latitude": row["latitude"],
        "longitude": row["longitude"],
    }


def _create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_hex(24)
    conn.execute("INSERT INTO sessions (token, user_id) VALUES (?, ?)", (token, user_id))
    conn.commit()
    return token


def get_optional_user(authorization: Optional[str] = Header(None)) -> Optional[Dict[str, Any]]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        return None
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT u.* FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        return _user_dict(row) if row else None
    finally:
        conn.close()


def get_current_user(user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> Dict[str, Any]:
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required. Please log in.")
    return user


# ---------------- Endpoints ---------------- #


@app.get("/")
def root():
    return {"name": "AGRI-LINK API", "sdg": "SDG 2 - Zero Hunger", "docs": "/docs"}


@app.post("/register")
def register(payload: RegisterRequest):
    conn = get_conn()
    try:
        raw_uname = (payload.username or "").strip()
        if not raw_uname:
            slug = re.sub(r"[^a-z0-9]+", "", payload.name.lower())[:10] or payload.role
            raw_uname = f"{slug}_{payload.phone[-4:]}"

        existing = conn.execute(
            "SELECT id FROM users WHERE username = ? OR phone = ?",
            (raw_uname, payload.phone.strip()),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=400,
                detail="An account with this username or phone number already exists.",
            )

        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO users (username, name, phone, role, village_city, latitude, longitude, password_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                raw_uname,
                payload.name.strip(),
                payload.phone.strip(),
                payload.role,
                payload.village_city.strip(),
                payload.latitude,
                payload.longitude,
                hash_password(payload.password),
            ),
        )
        user_id = cur.lastrowid
        conn.commit()
        token = _create_session(conn, user_id)
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return {"token": token, "user": _user_dict(row)}
    finally:
        conn.close()


@app.post("/login")
def login(payload: LoginRequest):
    conn = get_conn()
    try:
        ident = payload.username.strip()
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? OR phone = ?",
            (ident, ident),
        ).fetchone()
        if not row or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid username/phone or password.")
        token = _create_session(conn, row["id"])
        return {"token": token, "user": _user_dict(row)}
    finally:
        conn.close()


@app.get("/me")
def me(user: Dict[str, Any] = Depends(get_current_user)):
    return {"user": user}


# ---------------- Listings ---------------- #


@app.get("/listings")
def list_listings(
    mine: bool = Query(False),
    product: Optional[str] = Query(None),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    conn = get_conn()
    try:
        query = """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l
            JOIN users u ON u.id = l.farmer_id
            WHERE 1=1
        """
        params: List[Any] = []
        if mine:
            if not user:
                raise HTTPException(status_code=401, detail="Login required to view your listings.")
            query += " AND l.farmer_id = ?"
            params.append(user["id"])
        if product:
            query += " AND LOWER(l.product_name) = LOWER(?)"
            params.append(product.strip())
        query += " ORDER BY l.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/listings")
def create_listing(payload: ListingCreate, user: Dict[str, Any] = Depends(get_current_user)):
    if user["role"] != "farmer":
        raise HTTPException(status_code=403, detail="Only farmers can create produce listings.")
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO listings (farmer_id, product_name, quantity_kg, price_per_kg, available_date, village_city, latitude, longitude)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user["id"],
                payload.product_name.strip().title(),
                round(payload.quantity_kg, 2),
                round(payload.price_per_kg, 2),
                payload.available_date,
                user["village_city"],
                user["latitude"],
                user["longitude"],
            ),
        )
        lid = cur.lastrowid
        conn.commit()
        row = conn.execute(
            """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l JOIN users u ON u.id = l.farmer_id
            WHERE l.id = ?
            """,
            (lid,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.put("/listings/{listing_id}")
def update_listing(
    listing_id: int,
    payload: ListingUpdate,
    user: Dict[str, Any] = Depends(get_current_user),
):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Listing not found.")
        if existing["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only edit your own listings.")

        new_prod = payload.product_name.strip().title() if payload.product_name else existing["product_name"]
        new_qty = round(payload.quantity_kg, 2) if payload.quantity_kg is not None else existing["quantity_kg"]
        new_price = round(payload.price_per_kg, 2) if payload.price_per_kg is not None else existing["price_per_kg"]
        new_date = payload.available_date if payload.available_date else existing["available_date"]

        conn.execute(
            """
            UPDATE listings
            SET product_name = ?, quantity_kg = ?, price_per_kg = ?, available_date = ?
            WHERE id = ?
            """,
            (new_prod, new_qty, new_price, new_date, listing_id),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l JOIN users u ON u.id = l.farmer_id
            WHERE l.id = ?
            """,
            (listing_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.delete("/listings/{listing_id}")
def delete_listing(listing_id: int, user: Dict[str, Any] = Depends(get_current_user)):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Listing not found.")
        if existing["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only delete your own listings.")

        active_orders = conn.execute(
            "SELECT COUNT(*) FROM orders WHERE listing_id = ? AND status != 'Delivered'",
            (listing_id,),
        ).fetchone()[0]
        if active_orders > 0:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete listing while it has active Pending/Accepted/Dispatched orders.",
            )

        conn.execute("DELETE FROM listings WHERE id = ?", (listing_id,))
        conn.commit()
        return {"deleted": True, "id": listing_id}
    finally:
        conn.close()


# ---------------- Requirements ---------------- #


@app.get("/requirements")
def list_requirements(
    mine: bool = Query(False),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    conn = get_conn()
    try:
        query = """
            SELECT r.*, u.name AS buyer_name, u.phone AS buyer_phone
            FROM requirements r
            JOIN users u ON u.id = r.buyer_id
            WHERE 1=1
        """
        params: List[Any] = []
        if mine:
            if not user:
                raise HTTPException(status_code=401, detail="Login required to view your requirements.")
            query += " AND r.buyer_id = ?"
            params.append(user["id"])
        query += " ORDER BY r.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/requirements")
def create_requirement(payload: RequirementCreate, user: Dict[str, Any] = Depends(get_current_user)):
    if user["role"] != "buyer":
        raise HTTPException(status_code=403, detail="Only buyers can post produce requirements.")
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO requirements (buyer_id, product_name, required_qty_kg, needed_by_date, max_price, max_distance_km, village_city, latitude, longitude, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open')
            """,
            (
                user["id"],
                payload.product_name.strip().title(),
                round(payload.required_qty_kg, 2),
                payload.needed_by_date,
                round(payload.max_price, 2) if payload.max_price is not None else None,
                round(payload.max_distance_km, 2),
                user["village_city"],
                user["latitude"],
                user["longitude"],
            ),
        )
        rid = cur.lastrowid
        conn.commit()
        row = conn.execute(
            """
            SELECT r.*, u.name AS buyer_name, u.phone AS buyer_phone
            FROM requirements r JOIN users u ON u.id = r.buyer_id
            WHERE r.id = ?
            """,
            (rid,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


@app.delete("/requirements/{req_id}")
def delete_requirement(req_id: int, user: Dict[str, Any] = Depends(get_current_user)):
    conn = get_conn()
    try:
        existing = conn.execute("SELECT * FROM requirements WHERE id = ?", (req_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Requirement not found.")
        if existing["buyer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="You can only delete your own requirements.")
        conn.execute("DELETE FROM requirements WHERE id = ?", (req_id,))
        conn.commit()
        return {"deleted": True, "id": req_id}
    finally:
        conn.close()


# ---------------- AI Matching ---------------- #


@app.get("/match/{requirement_id}")
def get_matches(requirement_id: int, mode: str = Query("individual")):
    conn = get_conn()
    try:
        req_row = conn.execute(
            """
            SELECT r.*, u.name AS buyer_name, u.phone AS buyer_phone
            FROM requirements r JOIN users u ON u.id = r.buyer_id
            WHERE r.id = ?
            """,
            (requirement_id,),
        ).fetchone()
        if not req_row:
            raise HTTPException(status_code=404, detail="Requirement not found.")

        listing_rows = conn.execute(
            """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l JOIN users u ON u.id = l.farmer_id
            WHERE l.quantity_kg > 0
            """
        ).fetchall()

        req_dict = dict(req_row)
        listings_list = [dict(r) for r in listing_rows]
        return match_requirement(req_dict, listings_list, mode=mode)
    finally:
        conn.close()


@app.get("/farmer/listings/{listing_id}/buyers")
def find_buyers_for_listing(listing_id: int):
    conn = get_conn()
    try:
        lst_row = conn.execute(
            """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l JOIN users u ON u.id = l.farmer_id
            WHERE l.id = ?
            """,
            (listing_id,),
        ).fetchone()
        if not lst_row:
            raise HTTPException(status_code=404, detail="Listing not found.")

        req_rows = conn.execute(
            """
            SELECT r.*, u.name AS buyer_name, u.phone AS buyer_phone
            FROM requirements r JOIN users u ON u.id = r.buyer_id
            """
        ).fetchall()

        buyers = match_listing_to_buyers(dict(lst_row), [dict(r) for r in req_rows])
        return {"listing": dict(lst_row), "buyers": buyers}
    finally:
        conn.close()


# ---------------- Orders ---------------- #


@app.post("/orders")
def create_order(payload: OrderCreate, user: Dict[str, Any] = Depends(get_current_user)):
    if user["role"] != "buyer":
        raise HTTPException(status_code=403, detail="Only buyers can place orders.")

    items: List[OrderItemInput] = []
    if payload.items and len(payload.items) > 0:
        items = payload.items
    elif payload.listing_id is not None and payload.quantity_kg is not None:
        items = [OrderItemInput(listing_id=payload.listing_id, quantity_kg=payload.quantity_kg)]
    else:
        raise HTTPException(status_code=400, detail="Provide either listing_id & quantity_kg or items list.")

    bulk_order_id = (
        f"BULK-{uuid.uuid4().hex[:8].upper()}"
        if (payload.is_bulk or len(items) > 1)
        else None
    )

    conn = get_conn()
    try:
        created_orders: List[Dict[str, Any]] = []
        cur = conn.cursor()

        for item in items:
            lst = conn.execute(
                """
                SELECT l.*, u.name AS farmer_name
                FROM listings l JOIN users u ON u.id = l.farmer_id
                WHERE l.id = ?
                """,
                (item.listing_id,),
            ).fetchone()
            if not lst:
                raise HTTPException(status_code=404, detail=f"Listing #{item.listing_id} not found.")
            if item.quantity_kg > lst["quantity_kg"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Requested {item.quantity_kg} kg exceeds available stock ({lst['quantity_kg']} kg) from {lst['farmer_name']}.",
                )

            dist = round(
                haversine_km(user["latitude"], user["longitude"], lst["latitude"], lst["longitude"]),
                2,
            )
            total_price = round(item.quantity_kg * lst["price_per_kg"], 2)

            cur.execute(
                """
                INSERT INTO orders (
                    requirement_id, listing_id, buyer_id, farmer_id, bulk_order_id,
                    product_name, quantity_kg, price_per_kg, total_price, status, distance_km
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
                """,
                (
                    payload.requirement_id,
                    lst["id"],
                    user["id"],
                    lst["farmer_id"],
                    bulk_order_id,
                    lst["product_name"],
                    round(item.quantity_kg, 2),
                    lst["price_per_kg"],
                    total_price,
                    dist,
                ),
            )
            oid = cur.lastrowid
            row = conn.execute(
                """
                SELECT o.*, b.name AS buyer_name, b.village_city AS buyer_location,
                       f.name AS farmer_name, f.village_city AS farmer_location
                FROM orders o
                JOIN users b ON b.id = o.buyer_id
                JOIN users f ON f.id = o.farmer_id
                WHERE o.id = ?
                """,
                (oid,),
            ).fetchone()
            created_orders.append(dict(row))

        conn.commit()
        return {
            "bulk_order_id": bulk_order_id,
            "orders": created_orders,
        }
    finally:
        conn.close()


@app.get("/orders")
def list_orders(
    scope: str = Query("mine"),
    user: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    conn = get_conn()
    try:
        query = """
            SELECT o.*, b.name AS buyer_name, b.phone AS buyer_phone, b.village_city AS buyer_location,
                   f.name AS farmer_name, f.phone AS farmer_phone, f.village_city AS farmer_location
            FROM orders o
            JOIN users b ON b.id = o.buyer_id
            JOIN users f ON f.id = o.farmer_id
            WHERE 1=1
        """
        params: List[Any] = []
        if scope != "all" and user:
            if user["role"] == "farmer":
                query += " AND o.farmer_id = ?"
                params.append(user["id"])
            else:
                query += " AND o.buyer_id = ?"
                params.append(user["id"])
        query += " ORDER BY o.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    user: Dict[str, Any] = Depends(get_current_user),
):
    new_status = payload.status.strip().title()
    if new_status not in ALLOWED_ORDER_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{payload.status}'. Must be one of: {', '.join(ALLOWED_ORDER_STATUSES)}.",
        )

    conn = get_conn()
    try:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            raise HTTPException(status_code=404, detail="Order not found.")
        if order["farmer_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the assigned farmer can update order status.")

        current_status = order["status"]
        expected_next = VALID_TRANSITIONS.get(current_status)
        if new_status != expected_next:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition order from '{current_status}' to '{new_status}'. Expected '{expected_next}'.",
            )

        # Deduct quantity from listing when farmer accepts the order
        if new_status == "Accepted" and order["listing_id"] is not None:
            lst = conn.execute("SELECT * FROM listings WHERE id = ?", (order["listing_id"],)).fetchone()
            if not lst:
                raise HTTPException(status_code=400, detail="Associated produce listing no longer exists.")
            if lst["quantity_kg"] < order["quantity_kg"]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock left in listing ({lst['quantity_kg']} kg available, {order['quantity_kg']} kg ordered).",
                )
            remaining_qty = round(lst["quantity_kg"] - order["quantity_kg"], 2)
            conn.execute(
                "UPDATE listings SET quantity_kg = ? WHERE id = ?",
                (remaining_qty, lst["id"]),
            )

        conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        conn.commit()

        row = conn.execute(
            """
            SELECT o.*, b.name AS buyer_name, b.phone AS buyer_phone, b.village_city AS buyer_location,
                   f.name AS farmer_name, f.phone AS farmer_phone, f.village_city AS farmer_location
            FROM orders o
            JOIN users b ON b.id = o.buyer_id
            JOIN users f ON f.id = o.farmer_id
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


# ---------------- Map Data ---------------- #


@app.get("/map-data")
def get_map_data():
    conn = get_conn()
    try:
        farmer_rows = conn.execute(
            """
            SELECT u.id, u.name, u.village_city, u.latitude, u.longitude,
                   COUNT(l.id) AS listing_count,
                   COALESCE(GROUP_CONCAT(DISTINCT l.product_name), '') AS products
            FROM users u
            LEFT JOIN listings l ON l.farmer_id = u.id AND l.quantity_kg > 0
            WHERE u.role = 'farmer'
            GROUP BY u.id
            """
        ).fetchall()

        buyer_rows = conn.execute(
            """
            SELECT u.id, u.name, u.village_city, u.latitude, u.longitude,
                   COUNT(r.id) AS requirement_count,
                   COALESCE(GROUP_CONCAT(DISTINCT r.product_name), '') AS needs
            FROM users u
            LEFT JOIN requirements r ON r.buyer_id = u.id
            WHERE u.role = 'buyer'
            GROUP BY u.id
            """
        ).fetchall()

        # Active & recent orders as map pairs
        order_pairs = conn.execute(
            """
            SELECT o.id, o.product_name, o.quantity_kg, o.status, o.distance_km,
                   f.id AS farmer_id, f.name AS farmer_name, f.latitude AS farmer_lat, f.longitude AS farmer_lon,
                   b.id AS buyer_id, b.name AS buyer_name, b.latitude AS buyer_lat, b.longitude AS buyer_lon
            FROM orders o
            JOIN users f ON f.id = o.farmer_id
            JOIN users b ON b.id = o.buyer_id
            ORDER BY o.id DESC
            """
        ).fetchall()

        pairs: List[Dict[str, Any]] = []
        seen_edges = set()
        for op in order_pairs:
            key = (op["farmer_id"], op["buyer_id"], op["product_name"])
            seen_edges.add(key)
            pairs.append(
                {
                    "id": f"order-{op['id']}",
                    "type": "order",
                    "status": op["status"],
                    "product_name": op["product_name"],
                    "quantity_kg": op["quantity_kg"],
                    "distance_km": op["distance_km"],
                    "farmer_name": op["farmer_name"],
                    "buyer_name": op["buyer_name"],
                    "farmer_lat": op["farmer_lat"],
                    "farmer_lon": op["farmer_lon"],
                    "buyer_lat": op["buyer_lat"],
                    "buyer_lon": op["buyer_lon"],
                }
            )

        # Also add top AI-matched pairs for open requirements
        req_rows = conn.execute(
            """
            SELECT r.*, u.name AS buyer_name, u.phone AS buyer_phone
            FROM requirements r JOIN users u ON u.id = r.buyer_id
            WHERE r.status = 'Open'
            """
        ).fetchall()
        lst_rows = conn.execute(
            """
            SELECT l.*, u.name AS farmer_name, u.phone AS farmer_phone
            FROM listings l JOIN users u ON u.id = l.farmer_id
            WHERE l.quantity_kg > 0
            """
        ).fetchall()
        all_listings = [dict(r) for r in lst_rows]

        for req in req_rows:
            res = match_requirement(dict(req), all_listings, mode="bulk")
            for m in res["matches"][:2]:
                key = (m["farmer_id"], req["buyer_id"], req["product_name"])
                if key in seen_edges:
                    continue
                seen_edges.add(key)
                pairs.append(
                    {
                        "id": f"match-{req['id']}-{m['listing_id']}",
                        "type": "ai_match",
                        "status": f"Score {m['score']}",
                        "product_name": req["product_name"],
                        "quantity_kg": m.get("allocated_kg", m["available_qty_kg"]),
                        "distance_km": m["distance_km"],
                        "farmer_name": m["farmer_name"],
                        "buyer_name": req["buyer_name"],
                        "farmer_lat": m["farmer_lat"],
                        "farmer_lon": m["farmer_lon"],
                        "buyer_lat": req["latitude"],
                        "buyer_lon": req["longitude"],
                    }
                )

        return {
            "farmers": [dict(f) for f in farmer_rows],
            "buyers": [dict(b) for b in buyer_rows],
            "pairs": pairs,
        }
    finally:
        conn.close()


# ---------------- Metrics & Evaluation ---------------- #


@app.get("/metrics")
def get_metrics():
    conn = get_conn()
    try:
        # 1. Matching accuracy / relevance (% of top-3 matches within buyer's max distance & product-correct)
        req_rows = conn.execute(
            "SELECT r.*, u.name AS buyer_name FROM requirements r JOIN users u ON u.id = r.buyer_id"
        ).fetchall()
        lst_rows = conn.execute(
            "SELECT l.*, u.name AS farmer_name FROM listings l JOIN users u ON u.id = l.farmer_id WHERE l.quantity_kg > 0"
        ).fetchall()
        all_listings = [dict(r) for r in lst_rows]

        top3_total = 0
        top3_relevant = 0
        ai_distances: List[float] = []
        baseline_distances: List[float] = []

        for req in req_rows:
            req_d = dict(req)
            res = match_requirement(req_d, all_listings, mode="bulk")
            top3 = res["matches"][:3]
            for m in top3:
                top3_total += 1
                within_dist = m["distance_km"] <= float(req_d["max_distance_km"])
                same_prod = m["product_name"].strip().lower() == req_d["product_name"].strip().lower()
                if within_dist and same_prod:
                    top3_relevant += 1

            # Transport distance reduction vs farthest regional farmer for same crop
            same_crop_dists = [
                haversine_km(req_d["latitude"], req_d["longitude"], l["latitude"], l["longitude"])
                for l in all_listings
                if l["product_name"].strip().lower() == req_d["product_name"].strip().lower()
            ]
            if res["matches"] and same_crop_dists:
                ai_distances.append(res["matches"][0]["distance_km"])
                baseline_distances.append(max(same_crop_dists))

        matching_accuracy_pct = round((top3_relevant / top3_total) * 100.0, 1) if top3_total else 100.0

        # 2. Order-processing success rate (accepted/dispatched/delivered over total)
        order_rows = conn.execute("SELECT status FROM orders").fetchall()
        total_orders = len(order_rows)
        status_counts = {s: 0 for s in ALLOWED_ORDER_STATUSES}
        for r in order_rows:
            status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
        successful_orders = (
            status_counts["Accepted"] + status_counts["Dispatched"] + status_counts["Delivered"]
        )
        order_success_rate_pct = (
            round((successful_orders / total_orders) * 100.0, 1) if total_orders else 0.0
        )

        # 3. Average API response time in ms
        avg_row = conn.execute(
            "SELECT AVG(duration_ms) AS avg_ms, COUNT(*) AS cnt FROM api_metrics"
        ).fetchone()
        avg_api_ms = round(float(avg_row["avg_ms"] or 0.0), 2)
        api_call_count = int(avg_row["cnt"] or 0)

        # 4. Location calculation accuracy vs geopy reference
        ref_pairs = [
            ("Avadi -> Thiruninravur", (13.1143, 80.0970), (13.1180, 80.0250)),
            ("Avadi -> Vellore", (13.1143, 80.0970), (12.9165, 79.1325)),
            ("Poonamallee -> Kanchipuram", (13.0473, 80.0945), (12.8342, 79.7036)),
            ("Ambattur -> Chengalpattu", (13.1143, 80.1548), (12.6819, 79.9888)),
            ("Tiruvallur -> Tambaram", (13.1438, 79.9089), (12.9249, 80.1000)),
        ]
        err_vs_great_circle: List[float] = []
        err_vs_geodesic: List[float] = []
        comparisons = []
        for label, p1, p2 in ref_pairs:
            ours = haversine_km(p1[0], p1[1], p2[0], p2[1])
            gc = great_circle(p1, p2).km
            gd = geodesic(p1, p2).km
            e_gc = abs(ours - gc) / max(gc, 1e-6) * 100.0
            e_gd = abs(ours - gd) / max(gd, 1e-6) * 100.0
            err_vs_great_circle.append(e_gc)
            err_vs_geodesic.append(e_gd)
            comparisons.append(
                {
                    "pair": label,
                    "haversine_km": round(ours, 3),
                    "geopy_geodesic_km": round(gd, 3),
                    "error_pct": round(e_gd, 3),
                }
            )
        mean_err_pct = round(sum(err_vs_geodesic) / len(err_vs_geodesic), 3)
        spherical_err_pct = round(sum(err_vs_great_circle) / len(err_vs_great_circle), 4)
        location_accuracy_pct = round(100.0 - mean_err_pct, 2)

        # 5. Estimated transport distance reduction
        avg_ai_dist = round(sum(ai_distances) / len(ai_distances), 2) if ai_distances else 0.0
        avg_baseline_dist = (
            round(sum(baseline_distances) / len(baseline_distances), 2)
            if baseline_distances
            else 0.0
        )
        distance_reduction_pct = (
            round(((avg_baseline_dist - avg_ai_dist) / avg_baseline_dist) * 100.0, 1)
            if avg_baseline_dist > 0
            else 0.0
        )

        return {
            "matching_accuracy_pct": matching_accuracy_pct,
            "top3_evaluated": top3_total,
            "top3_relevant": top3_relevant,
            "order_success_rate_pct": order_success_rate_pct,
            "total_orders": total_orders,
            "order_status_counts": status_counts,
            "avg_api_response_ms": avg_api_ms,
            "api_calls_measured": api_call_count,
            "location_accuracy_pct": location_accuracy_pct,
            "location_error_pct": mean_err_pct,
            "spherical_error_pct": spherical_err_pct,
            "location_comparisons": comparisons,
            "distance_reduction_pct": distance_reduction_pct,
            "avg_ai_distance_km": avg_ai_dist,
            "avg_baseline_distance_km": avg_baseline_dist,
        }
    finally:
        conn.close()


@app.post("/metrics/run-tests")
def run_metrics_tests():
    results = run_predefined_tests()
    passed_count = sum(1 for r in results if r["passed"])
    return {
        "passed_count": passed_count,
        "total_count": len(results),
        "all_passed": passed_count == len(results),
        "results": results,
    }
