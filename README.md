# 🌾 AGRI-LINK: AI-Assisted Farmer–Buyer Matching Platform

**SDG 2 – Zero Hunger | Designathon 2.0 2026**

AGRI-LINK connects small-scale farmers directly with nearby buyers (supermarkets, wholesalers, hotels, and retailers) using Haversine geo-filtering, a weighted AI matching engine (Individual & Bulk multi-farmer aggregation), alternative buyer discovery for unsold produce, and live OpenStreetMap routing visualization.

---

## Architecture Diagram

```text
+-----------------------------------------------------------------------+
|                       FRONTEND (React + Vite :5173)                   |
|  - Landing / Auth (Map Location Picker + Demo Credentials + EN/தமிழ்) |
|  - Farmer Dashboard (CRUD Listings + Find Buyers + Order Updates)     |
|  - Buyer Dashboard (Post Requirements + Find Matches + Orders)        |
|  - Matches View (Individual Mode / Greedy Bulk Mode + Explanations)   |
|  - Interactive Map (React-Leaflet + OpenStreetMap + Distance Lines)   |
|  - Metrics & Evaluation Dashboard (Live KPIs + 4 Automated Scenarios) |
+-----------------------------------+-----------------------------------+
                                    | REST JSON + Bearer Token (CORS)
                                    v
+-----------------------------------------------------------------------+
|                    BACKEND (Python FastAPI :8000)                     |
|  main.py       - REST endpoints, PBKDF2 password hashing, middleware  |
|  matching.py   - Haversine distance, 0-100 AI scoring, Bulk greedy    |
|                  aggregator, Alternative buyer discovery, 4 test cases|
|  seed.py       - Auto-seeds 12 TN farmers, 6 buyers, crops, orders    |
+-----------------------------------+-----------------------------------+
                                    | sqlite3
                                    v
+-----------------------------------------------------------------------+
|                    SQLite Database (backend/agrilink.db)              |
|  Tables: users, sessions, listings, requirements, orders, api_metrics |
+-----------------------------------------------------------------------+
```

---

## Setup & One-Command Run

### Prerequisites
- Python 3.10+
- Node.js 18+ and npm

### 1. Install Dependencies
```bash
cd backend && pip install -r requirements.txt
cd ../frontend && npm install
```

### 2. Run Both Servers (One-Command per OS)

**Windows (PowerShell):**
```powershell
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd backend; python -m uvicorn main:app --host 0.0.0.0 --port 8000"; Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd frontend; npm run dev"
```

**macOS / Linux (Bash):**
```bash
(cd backend && python3 -m uvicorn main:app --host 0.0.0.0 --port 8000) & (cd frontend && npm run dev)
```

- **Frontend App:** http://localhost:5173
- **Backend API & Swagger Docs:** http://localhost:8000/docs

### 3. Run Backend Tests
```bash
python -m pytest backend/test_matching.py -v
```

---

## Demo Credentials
- **Demo Farmer:** `farmer1` / `farmer123` (Ravi Kumar — Avadi)
- **Demo Buyer:** `buyer1` / `buyer123` (Avadi Fresh Supermarket — Avadi)

---

## Live Demo Script (3-Minute Walkthrough)

1. **Landing & Bilingual UI:** Open http://localhost:5173, toggle `EN / தமிழ்` in the navbar, and click **Get Started**.
2. **Farmer Flow:** Log in as `farmer1 / farmer123` (or register a new account by clicking on the Leaflet map to pick coordinates). Add a new produce listing (e.g., `Carrot`, `120 kg`, `₹40/kg`). Click **Find Buyers** on any unsold listing to trigger Alternative Buyer Discovery.
3. **Buyer Flow & Individual Match:** Log in as `buyer1 / buyer123`. Post a requirement (e.g., `Carrot`, `50 kg`, `max distance 25 km`) and click **Find Matches** to see ranked single farmers with 0–100 weighted score breakdowns (`Distance 40% + Quantity 30% + Availability 20% + Price 10%`) and human-readable explanations. Click **Confirm Order**.
4. **Bulk Aggregation Mode:** On the Matches page, select the `650 kg Onion` requirement where no single farmer has enough stock. Switch to **Bulk Mode** to see the greedy multi-farmer breakdown (`Farmer A + Farmer B + Farmer C = 650kg`), combined average distance, and click **Confirm Bulk Order** (creates linked orders under one `BULK-...` ID).
5. **Order Lifecycle & Stock Deduction:** Switch back to `farmer1` (or view Orders), click **Accept & Deduct Stock** (`Pending → Accepted`), then **Mark Dispatched → Mark Delivered** — watch listing quantity automatically decrease on acceptance.
6. **Map View:** Open **Map** to inspect green farmer markers, blue buyer markers, and distance-labeled route lines across Chennai / Tamil Nadu.
7. **Evaluation Metrics:** Open **Metrics** to review live Matching Accuracy %, Order Success Rate %, Middleware API Response Time (ms), Haversine vs Geopy Accuracy %, Transport Distance Reduction %, and click **Run Test Cases** to execute the 4 automated scenarios live.

---

## Deploying to Render

1. **Backend Web Service** (Root Directory: `backend`)
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Environment Variables:**
     - `FRONTEND_URL`: your Render Static Site URL (e.g. `https://agri-link-frontend.onrender.com`)
     - `CORS_ORIGINS` (optional): comma-separated extra allowed origins (all `https://*.onrender.com` origins and `http://localhost:5173` are allowed by default)

2. **Frontend Static Site** (Root Directory: `frontend`)
   - **Build Command:** `npm install && npm run build`
   - **Publish Directory:** `dist`
   - **Environment Variables:**
     - `VITE_API_URL`: your Render Backend Web Service URL (e.g. `https://agri-link-api.onrender.com`)

