import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest, getStoredUser, setAuthSession } from './api';
import { TRANSLATIONS } from './i18n';
import { LocationPickerMap, NetworkMap } from './MapComponents';

const CROPS = [
  'Tomato',
  'Onion',
  'Potato',
  'Rice',
  'Banana',
  'Brinjal',
  'Carrot',
  'Groundnut',
  'Chilli',
  'Coconut',
];

const ORDER_STEPS = ['Pending', 'Accepted', 'Dispatched', 'Delivered'];
const NEXT_STATUS = {
  Pending: 'Accepted',
  Accepted: 'Dispatched',
  Dispatched: 'Delivered',
};

function todayPlus(days = 0) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

export default function App() {
  const [page, setPage] = useState('landing');
  const [lang, setLang] = useState('en');
  const [user, setUser] = useState(() => getStoredUser());
  const [loading, setLoading] = useState(false);
  const [toast, setToast] = useState(null);

  // Domain state
  const [listings, setListings] = useState([]);
  const [requirements, setRequirements] = useState([]);
  const [allRequirements, setAllRequirements] = useState([]);
  const [orders, setOrders] = useState([]);
  const [selectedReqId, setSelectedReqId] = useState(null);
  const [matchMode, setMatchMode] = useState('individual');
  const [matchData, setMatchData] = useState(null);
  const [altBuyers, setAltBuyers] = useState(null);
  const [mapData, setMapData] = useState(null);
  const [showAiPairs, setShowAiPairs] = useState(true);
  const [metrics, setMetrics] = useState(null);
  const [testResults, setTestResults] = useState(null);

  // Auth forms
  const [authTab, setAuthTab] = useState('login');
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [regForm, setRegForm] = useState({
    name: '',
    username: '',
    phone: '',
    role: 'farmer',
    village_city: 'Avadi',
    latitude: 13.1143,
    longitude: 80.097,
    password: '',
  });

  // Farmer listing form
  const [editingListingId, setEditingListingId] = useState(null);
  const [listingForm, setListingForm] = useState({
    product_name: 'Tomato',
    quantity_kg: 100,
    price_per_kg: 26,
    available_date: todayPlus(0),
  });

  // Buyer requirement form
  const [reqForm, setReqForm] = useState({
    product_name: 'Tomato',
    required_qty_kg: 80,
    needed_by_date: todayPlus(4),
    max_price: 35,
    max_distance_km: 35,
  });

  // Orders filter
  const [orderScope, setOrderScope] = useState('mine');

  const t = TRANSLATIONS[lang];

  const notify = useCallback((message, type = 'success') => {
    setToast({ message, type });
    setTimeout(() => {
      setToast((prev) => (prev && prev.message === message ? null : prev));
    }, 3800);
  }, []);

  const loadAllRequirements = useCallback(async () => {
    try {
      const data = await apiRequest('/requirements');
      setAllRequirements(data);
      setSelectedReqId((prev) => prev || (data[0] ? data[0].id : null));
    } catch {
      // handled on demand
    }
  }, []);

  const loadFarmerData = useCallback(async () => {
    if (!user || user.role !== 'farmer') return;
    setLoading(true);
    try {
      const [myL, myO] = await Promise.all([
        apiRequest('/listings?mine=true'),
        apiRequest('/orders?scope=mine'),
      ]);
      setListings(myL);
      setOrders(myO);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [user, notify]);

  const loadBuyerData = useCallback(async () => {
    if (!user || user.role !== 'buyer') return;
    setLoading(true);
    try {
      const [myR, myO] = await Promise.all([
        apiRequest('/requirements?mine=true'),
        apiRequest('/orders?scope=mine'),
      ]);
      setRequirements(myR);
      setOrders(myO);
      if (myR.length > 0) {
        setSelectedReqId((prev) =>
          myR.some((r) => r.id === prev) ? prev : myR[0].id
        );
      }
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [user, notify]);

  const loadMatches = useCallback(
    async (reqId, mode) => {
      if (!reqId) return;
      setLoading(true);
      try {
        const data = await apiRequest(`/match/${reqId}?mode=${mode}`);
        setMatchData(data);
      } catch (err) {
        notify(err.message, 'error');
      } finally {
        setLoading(false);
      }
    },
    [notify]
  );

  const loadOrders = useCallback(
    async (scopeVal = orderScope) => {
      setLoading(true);
      try {
        const effectiveScope = user ? scopeVal : 'all';
        const data = await apiRequest(`/orders?scope=${effectiveScope}`);
        setOrders(data);
      } catch (err) {
        notify(err.message, 'error');
      } finally {
        setLoading(false);
      }
    },
    [user, orderScope, notify]
  );

  const loadMap = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiRequest('/map-data');
      setMapData(data);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  const loadMetrics = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiRequest('/metrics');
      setMetrics(data);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [notify]);

  // Verify token on initial mount
  useEffect(() => {
    loadAllRequirements();
    if (user) {
      apiRequest('/me')
        .then((res) => setUser(res.user))
        .catch(() => {
          setAuthSession(null, null);
          setUser(null);
        });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load page data on navigation
  useEffect(() => {
    if (page === 'farmer') loadFarmerData();
    if (page === 'buyer') loadBuyerData();
    if (page === 'matches') {
      loadAllRequirements();
      if (selectedReqId) loadMatches(selectedReqId, matchMode);
    }
    if (page === 'map') loadMap();
    if (page === 'orders') loadOrders(orderScope);
    if (page === 'metrics') loadMetrics();
  }, [
    page,
    selectedReqId,
    matchMode,
    orderScope,
    loadFarmerData,
    loadBuyerData,
    loadAllRequirements,
    loadMatches,
    loadMap,
    loadOrders,
    loadMetrics,
  ]);

  // ---------------- Handlers ---------------- #

  async function handleLogin(e) {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/login', {
        method: 'POST',
        body: JSON.stringify(loginForm),
      });
      setAuthSession(res.token, res.user);
      setUser(res.user);
      notify(`Welcome back, ${res.user.name}!`);
      setPage(res.user.role === 'farmer' ? 'farmer' : 'buyer');
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function quickDemoLogin(username, password) {
    setLoading(true);
    try {
      const res = await apiRequest('/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      setAuthSession(res.token, res.user);
      setUser(res.user);
      notify(`Signed in as ${res.user.name} (${res.user.role})`);
      setPage(res.user.role === 'farmer' ? 'farmer' : 'buyer');
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleRegister(e) {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/register', {
        method: 'POST',
        body: JSON.stringify({
          ...regForm,
          latitude: Number(regForm.latitude),
          longitude: Number(regForm.longitude),
        }),
      });
      setAuthSession(res.token, res.user);
      setUser(res.user);
      notify(`Account created! Welcome, ${res.user.name}.`);
      setPage(res.user.role === 'farmer' ? 'farmer' : 'buyer');
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    setAuthSession(null, null);
    setUser(null);
    setAltBuyers(null);
    setMatchData(null);
    setSelectedReqId(null);
    setAuthTab('login');
    setLoginForm({ username: '', password: '' });
    setRegForm({
      name: '',
      username: '',
      phone: '',
      role: 'farmer',
      village_city: 'Avadi',
      latitude: 13.1143,
      longitude: 80.097,
      password: '',
    });
    notify('Logged out.');
    setPage('landing');
  }

  async function handleSaveListing(e) {
    e.preventDefault();
    setLoading(true);
    try {
      const payload = {
        ...listingForm,
        quantity_kg: Number(listingForm.quantity_kg),
        price_per_kg: Number(listingForm.price_per_kg),
      };
      if (editingListingId) {
        await apiRequest(`/listings/${editingListingId}`, {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        notify('Listing updated.');
        setEditingListingId(null);
      } else {
        await apiRequest('/listings', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        notify('Produce listing added!');
      }
      setListingForm({
        product_name: 'Tomato',
        quantity_kg: 100,
        price_per_kg: 26,
        available_date: todayPlus(0),
      });
      loadFarmerData();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleDeleteListing(id) {
    setLoading(true);
    try {
      await apiRequest(`/listings/${id}`, { method: 'DELETE' });
      notify('Listing deleted.');
      if (altBuyers && altBuyers.listing?.id === id) setAltBuyers(null);
      loadFarmerData();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleFindBuyers(listingId) {
    setLoading(true);
    try {
      const data = await apiRequest(`/farmer/listings/${listingId}/buyers`);
      setAltBuyers(data);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateRequirement(e) {
    e.preventDefault();
    setLoading(true);
    try {
      const created = await apiRequest('/requirements', {
        method: 'POST',
        body: JSON.stringify({
          product_name: reqForm.product_name,
          required_qty_kg: Number(reqForm.required_qty_kg),
          needed_by_date: reqForm.needed_by_date,
          max_price: reqForm.max_price ? Number(reqForm.max_price) : null,
          max_distance_km: Number(reqForm.max_distance_km),
        }),
      });
      notify('Requirement posted! Click Find Matches to see AI-ranked farmers.');
      await loadBuyerData();
      await loadAllRequirements();
      setSelectedReqId(created.id);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleDeleteRequirement(id) {
    setLoading(true);
    try {
      await apiRequest(`/requirements/${id}`, { method: 'DELETE' });
      notify('Requirement removed.');
      loadBuyerData();
      loadAllRequirements();
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmIndividualOrder(match) {
    if (!user || user.role !== 'buyer') {
      notify('Please sign in as a Buyer to confirm orders.', 'error');
      setPage('auth');
      return;
    }
    setLoading(true);
    try {
      await apiRequest('/orders', {
        method: 'POST',
        body: JSON.stringify({
          requirement_id: matchData.requirement.id,
          listing_id: match.listing_id,
          quantity_kg: matchData.requirement.required_qty_kg,
          is_bulk: false,
        }),
      });
      notify(`Order placed with ${match.farmer_name}!`);
      setPage('orders');
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmBulkOrder() {
    if (!user || user.role !== 'buyer') {
      notify('Please sign in as a Buyer to confirm bulk orders.', 'error');
      setPage('auth');
      return;
    }
    const allocs = matchData?.bulk_plan?.allocations || [];
    if (allocs.length === 0) return;

    setLoading(true);
    try {
      const res = await apiRequest('/orders', {
        method: 'POST',
        body: JSON.stringify({
          requirement_id: matchData.requirement.id,
          is_bulk: true,
          items: allocs.map((a) => ({
            listing_id: a.listing_id,
            quantity_kg: a.allocated_kg,
          })),
        }),
      });
      notify(`Bulk order ${res.bulk_order_id} created (${res.orders.length} farmers)!`);
      setPage('orders');
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleAdvanceOrderStatus(order) {
    const next = NEXT_STATUS[order.status];
    if (!next) return;
    setLoading(true);
    try {
      await apiRequest(`/orders/${order.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: next }),
      });
      notify(
        next === 'Accepted'
          ? `Order #${order.id} Accepted — ${order.quantity_kg} kg deducted from listing.`
          : `Order #${order.id} updated to ${next}.`
      );
      if (page === 'farmer') loadFarmerData();
      else loadOrders(orderScope);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  async function handleRunTests() {
    setLoading(true);
    try {
      const res = await apiRequest('/metrics/run-tests', { method: 'POST' });
      setTestResults(res);
      notify(`Test Suite: ${res.passed_count}/${res.total_count} scenarios passed.`);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setLoading(false);
    }
  }

  // ---------------- Render Sections ---------------- #

  function renderOrderCard(o) {
    const stepIdx = ORDER_STEPS.indexOf(o.status);
    const canAdvance = user && user.role === 'farmer' && user.id === o.farmer_id && NEXT_STATUS[o.status];
    return (
      <div className="card" key={o.id} style={{ marginBottom: '0.75rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: '0.5rem' }}>
          <div>
            <strong>
              Order #{o.id} — {o.product_name} ({o.quantity_kg} kg)
            </strong>{' '}
            {o.bulk_order_id && (
              <span className="badge badge-purple">{o.bulk_order_id}</span>
            )}
            <div style={{ fontSize: '0.88rem', color: '#52606d', marginTop: '0.2rem' }}>
              Farmer: <strong>{o.farmer_name}</strong> ({o.farmer_location}) → Buyer:{' '}
              <strong>{o.buyer_name}</strong> ({o.buyer_location}) • {o.distance_km} km • ₹
              {o.total_price} (₹{o.price_per_kg}/kg)
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span
              className={`badge ${
                o.status === 'Delivered'
                  ? 'badge-green'
                  : o.status === 'Pending'
                  ? 'badge-amber'
                  : 'badge-blue'
              }`}
            >
              {o.status}
            </span>
            {canAdvance && (
              <button
                className="btn btn-primary btn-sm"
                onClick={() => handleAdvanceOrderStatus(o)}
              >
                {NEXT_STATUS[o.status] === 'Accepted'
                  ? 'Accept & Deduct Stock'
                  : `Mark ${NEXT_STATUS[o.status]}`}
              </button>
            )}
          </div>
        </div>
        <div className="status-flow">
          {ORDER_STEPS.map((st, idx) => (
            <span
              key={st}
              className={`step-chip ${idx <= stepIdx ? 'reached' : ''}`}
            >
              {idx <= stepIdx ? '✓ ' : ''}
              {st}
            </span>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="navbar">
        <div className="brand" onClick={() => setPage('landing')}>
          <span>🌾</span>
          <span>{t.brand}</span>
        </div>

        <nav className="nav-links">
          {[
            ['landing', t.navHome],
            ['farmer', t.navFarmer],
            ['buyer', t.navBuyer],
            ['matches', t.navMatches],
            ['map', t.navMap],
            ['orders', t.navOrders],
            ['metrics', t.navMetrics],
          ].map(([key, label]) => (
            <button
              key={key}
              className={`nav-btn ${page === key ? 'active' : ''}`}
              onClick={() => setPage(key)}
            >
              {label}
            </button>
          ))}
        </nav>

        <div className="nav-right">
          <button
            className="lang-toggle"
            onClick={() => setLang((l) => (l === 'en' ? 'ta' : 'en'))}
            title="Switch Language"
          >
            {lang === 'en' ? 'EN / தமிழ்' : 'தமிழ் / EN'}
          </button>
          {user ? (
            <>
              <span className="user-pill">
                {user.name} ({user.role})
              </span>
              <button className="nav-btn" onClick={handleLogout}>
                {t.logout}
              </button>
            </>
          ) : (
            <button
              className={`nav-btn ${page === 'auth' ? 'active' : ''}`}
              onClick={() => setPage('auth')}
            >
              {t.navLogin}
            </button>
          )}
        </div>
      </header>

      <main className="container">
        {loading && <div className="loading-bar">{t.loading}</div>}

        {/* LANDING */}
        {page === 'landing' && (
          <div>
            <section className="hero">
              <span className="badge badge-green" style={{ marginBottom: '0.6rem' }}>
                SDG 2 — Zero Hunger
              </span>
              <h1>🌾 {t.brand}: {t.tagline}</h1>
              <p>
                Connecting small-scale Tamil Nadu farmers directly with nearby buyers using
                Haversine geo-matching, weighted AI scoring, multi-farmer bulk aggregation,
                and alternative buyer discovery to eliminate post-harvest food waste.
              </p>
              <div className="hero-actions">
                <button
                  className="btn btn-white"
                  onClick={() =>
                    setPage(user ? (user.role === 'farmer' ? 'farmer' : 'buyer') : 'auth')
                  }
                >
                  {t.getStarted} →
                </button>
                <button className="btn btn-outline" onClick={() => setPage('matches')}>
                  {t.navMatches}
                </button>
                <button className="btn btn-outline" onClick={() => setPage('map')}>
                  {t.exploreMap}
                </button>
                <button className="btn btn-outline" onClick={() => setPage('metrics')}>
                  {t.viewMetrics}
                </button>
              </div>
            </section>

            <div className="grid-2" style={{ marginBottom: '1.1rem' }}>
              <div className="card">
                <h3>⚠️ {t.problemTitle}</h3>
                <ul>
                  <li>Small farmers struggle to discover nearby buyers before produce spoils.</li>
                  <li>Individual farms cannot satisfy large supermarket or hotel orders alone.</li>
                  <li>Unsold stock lacks fast fallback buyer discovery.</li>
                  <li>Long-distance middlemen transport inflates costs and post-harvest loss.</li>
                </ul>
              </div>
              <div className="card">
                <h3>🤖 {t.solutionTitle}</h3>
                <ul>
                  <li>
                    <strong>AI Weighted Scoring (0–100):</strong> Distance (40%) + Quantity Fit
                    (30%) + Availability (20%) + Price (10%).
                  </li>
                  <li>
                    <strong>Individual & Bulk Modes:</strong> Automatically combines nearby
                    farmers greedily when one farm cannot meet large demand.
                  </li>
                  <li>
                    <strong>Alternative Buyer Discovery:</strong> One-click &ldquo;Find Buyers&rdquo;
                    for unsold farmer stock.
                  </li>
                  <li>
                    <strong>Real-Time Geo & Metrics:</strong> OpenStreetMap routing visualization
                    and live evaluation telemetry.
                  </li>
                </ul>
              </div>
            </div>

            <div className="grid-3">
              <div className="card">
                <h4>12 Seeded Farms</h4>
                <p style={{ margin: 0, color: '#52606d' }}>
                  Avadi, Thiruninravur, Poonamallee, Tiruvallur, Ambattur, Kanchipuram,
                  Chengalpattu &amp; Vellore with 10 fresh crops.
                </p>
              </div>
              <div className="card">
                <h4>6 Regional Buyers</h4>
                <p style={{ margin: 0, color: '#52606d' }}>
                  Supermarkets, wholesalers, hotels &amp; retailers posting live produce
                  requirements.
                </p>
              </div>
              <div className="card">
                <h4>End-to-End Orders</h4>
                <p style={{ margin: 0, color: '#52606d' }}>
                  Pending → Accepted → Dispatched → Delivered with automatic stock deduction
                  and shared bulk order IDs.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* AUTH */}
        {page === 'auth' && (
          <div className="grid-2">
            <div className="card">
              <div className="tabs" style={{ marginBottom: '1rem' }}>
                <button
                  className={`tab-btn ${authTab === 'login' ? 'active' : ''}`}
                  onClick={() => setAuthTab('login')}
                >
                  Login
                </button>
                <button
                  className={`tab-btn ${authTab === 'register' ? 'active' : ''}`}
                  onClick={() => setAuthTab('register')}
                >
                  Register
                </button>
              </div>

              {authTab === 'login' ? (
                <form onSubmit={handleLogin}>
                  <h3>{t.loginTitle}</h3>
                  <div className="form-group">
                    <label>Username or Phone</label>
                    <input
                      required
                      placeholder="e.g. farmer1 or buyer1"
                      value={loginForm.username}
                      onChange={(e) =>
                        setLoginForm({ ...loginForm, username: e.target.value })
                      }
                    />
                  </div>
                  <div className="form-group">
                    <label>Password</label>
                    <input
                      required
                      type="password"
                      placeholder="Enter password"
                      value={loginForm.password}
                      onChange={(e) =>
                        setLoginForm({ ...loginForm, password: e.target.value })
                      }
                    />
                  </div>
                  <button className="btn btn-primary" type="submit" disabled={loading}>
                    Sign In
                  </button>
                </form>
              ) : (
                <form onSubmit={handleRegister}>
                  <h3>{t.registerTitle}</h3>
                  <div className="form-grid">
                    <div className="form-group">
                      <label>Full Name</label>
                      <input
                        required
                        placeholder="e.g. Muthuvel S"
                        value={regForm.name}
                        onChange={(e) => setRegForm({ ...regForm, name: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Username (optional)</label>
                      <input
                        placeholder="e.g. muthu1"
                        value={regForm.username}
                        onChange={(e) => setRegForm({ ...regForm, username: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Phone</label>
                      <input
                        required
                        placeholder="9840012345"
                        value={regForm.phone}
                        onChange={(e) => setRegForm({ ...regForm, phone: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Role</label>
                      <select
                        value={regForm.role}
                        onChange={(e) => setRegForm({ ...regForm, role: e.target.value })}
                      >
                        <option value="farmer">Farmer</option>
                        <option value="buyer">Buyer</option>
                      </select>
                    </div>
                    <div className="form-group">
                      <label>Village / City</label>
                      <input
                        required
                        value={regForm.village_city}
                        onChange={(e) =>
                          setRegForm({ ...regForm, village_city: e.target.value })
                        }
                      />
                    </div>
                    <div className="form-group">
                      <label>Password</label>
                      <input
                        required
                        type="password"
                        minLength={4}
                        value={regForm.password}
                        onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Latitude</label>
                      <input
                        required
                        type="number"
                        step="any"
                        value={regForm.latitude}
                        onChange={(e) => setRegForm({ ...regForm, latitude: e.target.value })}
                      />
                    </div>
                    <div className="form-group">
                      <label>Longitude</label>
                      <input
                        required
                        type="number"
                        step="any"
                        value={regForm.longitude}
                        onChange={(e) => setRegForm({ ...regForm, longitude: e.target.value })}
                      />
                    </div>
                  </div>
                  <div style={{ marginBottom: '0.85rem' }}>
                    <LocationPickerMap
                      latitude={regForm.latitude}
                      longitude={regForm.longitude}
                      onChange={(lat, lon, city) =>
                        setRegForm((prev) => ({
                          ...prev,
                          latitude: lat,
                          longitude: lon,
                          village_city: city || prev.village_city,
                        }))
                      }
                    />
                  </div>
                  <button className="btn btn-primary" type="submit" disabled={loading}>
                    Create Account &amp; Sign In
                  </button>
                </form>
              )}
            </div>

            <div className="card">
              <h3>🔑 {t.demoCredentials}</h3>
              <p style={{ color: '#52606d' }}>
                Use these pre-seeded Tamil Nadu accounts to test both roles immediately:
              </p>
              <div
                className="card"
                style={{ background: '#f8fbf7', marginBottom: '0.85rem' }}
              >
                <strong>🌾 Demo Farmer</strong>
                <div>
                  Username: <code>farmer1</code> | Password: <code>farmer123</code>
                </div>
                <small style={{ color: '#52606d' }}>
                  Ravi Kumar — Avadi (Tomato, Onion, Brinjal listings + pending order)
                </small>
                <div style={{ marginTop: '0.55rem' }}>
                  <button
                    className="btn btn-primary btn-sm"
                    onClick={() => quickDemoLogin('farmer1', 'farmer123')}
                  >
                    Instant Farmer Login
                  </button>
                </div>
              </div>

              <div className="card" style={{ background: '#f5f9ff' }}>
                <strong>🛒 Demo Buyer</strong>
                <div>
                  Username: <code>buyer1</code> | Password: <code>buyer123</code>
                </div>
                <small style={{ color: '#52606d' }}>
                  Avadi Fresh Supermarket — Tomato (80kg Individual) &amp; Onion (650kg Bulk)
                </small>
                <div style={{ marginTop: '0.55rem' }}>
                  <button
                    className="btn btn-accent btn-sm"
                    onClick={() => quickDemoLogin('buyer1', 'buyer123')}
                  >
                    Instant Buyer Login
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* FARMER DASHBOARD */}
        {page === 'farmer' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">🌾 {t.farmerDashboard}</h2>
              {user && (
                <span className="badge badge-green">
                  📍 {user.village_city} ({user.latitude}, {user.longitude})
                </span>
              )}
            </div>

            {!user || user.role !== 'farmer' ? (
              <div className="card">
                <p>Sign in with a Farmer account to add, edit, and manage your produce listings.</p>
                <div className="hero-actions">
                  <button
                    className="btn btn-primary"
                    onClick={() => quickDemoLogin('farmer1', 'farmer123')}
                  >
                    Login as Demo Farmer (farmer1)
                  </button>
                  <button className="btn btn-outline" onClick={() => setPage('auth')}>
                    Go to Login / Register
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="card" style={{ marginBottom: '1.1rem' }}>
                  <h3>{editingListingId ? 'Edit Produce Listing' : t.addListing}</h3>
                  <form onSubmit={handleSaveListing}>
                    <div className="form-grid">
                      <div className="form-group">
                        <label>Product</label>
                        <input
                          list="crop-options"
                          required
                          value={listingForm.product_name}
                          onChange={(e) =>
                            setListingForm({ ...listingForm, product_name: e.target.value })
                          }
                        />
                        <datalist id="crop-options">
                          {CROPS.map((c) => (
                            <option key={c} value={c} />
                          ))}
                        </datalist>
                      </div>
                      <div className="form-group">
                        <label>Quantity (kg)</label>
                        <input
                          type="number"
                          required
                          min={editingListingId ? 0 : 1}
                          step="any"
                          value={listingForm.quantity_kg}
                          onChange={(e) =>
                            setListingForm({ ...listingForm, quantity_kg: e.target.value })
                          }
                        />
                      </div>
                      <div className="form-group">
                        <label>Price per kg (₹)</label>
                        <input
                          type="number"
                          required
                          min={1}
                          step="any"
                          value={listingForm.price_per_kg}
                          onChange={(e) =>
                            setListingForm({ ...listingForm, price_per_kg: e.target.value })
                          }
                        />
                      </div>
                      <div className="form-group">
                        <label>Available Date</label>
                        <input
                          type="date"
                          required
                          value={listingForm.available_date}
                          onChange={(e) =>
                            setListingForm({ ...listingForm, available_date: e.target.value })
                          }
                        />
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      <button className="btn btn-primary" type="submit">
                        {editingListingId ? 'Save Changes' : '+ Add Listing'}
                      </button>
                      {editingListingId && (
                        <button
                          type="button"
                          className="btn btn-outline"
                          onClick={() => setEditingListingId(null)}
                        >
                          Cancel
                        </button>
                      )}
                    </div>
                  </form>
                </div>

                <div className="card" style={{ marginBottom: '1.1rem' }}>
                  <h3>{t.myListings}</h3>
                  {listings.length === 0 ? (
                    <p style={{ color: '#52606d' }}>No produce listings yet. Add one above!</p>
                  ) : (
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Product</th>
                            <th>Qty (kg)</th>
                            <th>Price/kg</th>
                            <th>Available</th>
                            <th>Location</th>
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {listings.map((l) => (
                            <tr key={l.id}>
                              <td>
                                <strong>{l.product_name}</strong>
                              </td>
                              <td>{l.quantity_kg} kg</td>
                              <td>₹{l.price_per_kg}</td>
                              <td>{l.available_date}</td>
                              <td>{l.village_city}</td>
                              <td>
                                <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                                  <button
                                    className="btn btn-accent btn-sm"
                                    onClick={() => handleFindBuyers(l.id)}
                                  >
                                    🔍 {t.findBuyers}
                                  </button>
                                  <button
                                    className="btn btn-outline btn-sm"
                                    onClick={() => {
                                      setEditingListingId(l.id);
                                      setListingForm({
                                        product_name: l.product_name,
                                        quantity_kg: l.quantity_kg,
                                        price_per_kg: l.price_per_kg,
                                        available_date: l.available_date,
                                      });
                                    }}
                                  >
                                    Edit
                                  </button>
                                  <button
                                    className="btn btn-danger btn-sm"
                                    onClick={() => handleDeleteListing(l.id)}
                                  >
                                    Delete
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                {altBuyers && (
                  <div className="card" style={{ marginBottom: '1.1rem', borderColor: '#1565c0' }}>
                    <div className="page-header" style={{ marginBottom: '0.5rem' }}>
                      <h3 style={{ margin: 0 }}>
                        🔍 Alternative Buyer Discovery — {altBuyers.listing.product_name} (
                        {altBuyers.listing.quantity_kg} kg)
                      </h3>
                      <button
                        className="btn btn-outline btn-sm"
                        onClick={() => setAltBuyers(null)}
                      >
                        Close
                      </button>
                    </div>
                    {altBuyers.buyers.length === 0 ? (
                      <p style={{ color: '#52606d' }}>
                        No nearby open buyer requirements match this crop, price, and distance right now.
                      </p>
                    ) : (
                      <div className="grid-2">
                        {altBuyers.buyers.map((b) => (
                          <div key={b.requirement_id} className="card" style={{ background: '#f8fbff' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <strong>{b.buyer_name}</strong>
                              <span className="score-circle">Score {b.score}</span>
                            </div>
                            <div style={{ fontSize: '0.88rem', color: '#52606d', margin: '0.35rem 0' }}>
                              📍 {b.buyer_location} • 📞 {b.buyer_phone}
                            </div>
                            <div style={{ fontSize: '0.9rem' }}>{b.explanation}</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                <div>
                  <h3>Incoming Orders</h3>
                  {orders.length === 0 ? (
                    <div className="card">No orders assigned to you yet.</div>
                  ) : (
                    orders.map(renderOrderCard)
                  )}
                </div>
              </>
            )}
          </div>
        )}

        {/* BUYER DASHBOARD */}
        {page === 'buyer' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">🛒 {t.buyerDashboard}</h2>
              {user && (
                <span className="badge badge-blue">
                  📍 {user.village_city} ({user.latitude}, {user.longitude})
                </span>
              )}
            </div>

            {!user || user.role !== 'buyer' ? (
              <div className="card">
                <p>Sign in with a Buyer account to post produce requirements and confirm orders.</p>
                <div className="hero-actions">
                  <button
                    className="btn btn-accent"
                    onClick={() => quickDemoLogin('buyer1', 'buyer123')}
                  >
                    Login as Demo Buyer (buyer1)
                  </button>
                  <button className="btn btn-outline" onClick={() => setPage('auth')}>
                    Go to Login / Register
                  </button>
                </div>
              </div>
            ) : (
              <>
                <div className="card" style={{ marginBottom: '1.1rem' }}>
                  <h3>{t.postRequirement}</h3>
                  <form onSubmit={handleCreateRequirement}>
                    <div className="form-grid">
                      <div className="form-group">
                        <label>Product</label>
                        <input
                          list="buyer-crop-options"
                          required
                          value={reqForm.product_name}
                          onChange={(e) =>
                            setReqForm({ ...reqForm, product_name: e.target.value })
                          }
                        />
                        <datalist id="buyer-crop-options">
                          {CROPS.map((c) => (
                            <option key={c} value={c} />
                          ))}
                        </datalist>
                      </div>
                      <div className="form-group">
                        <label>Required Qty (kg)</label>
                        <input
                          type="number"
                          required
                          min={1}
                          step="any"
                          value={reqForm.required_qty_kg}
                          onChange={(e) =>
                            setReqForm({ ...reqForm, required_qty_kg: e.target.value })
                          }
                        />
                      </div>
                      <div className="form-group">
                        <label>Needed By Date</label>
                        <input
                          type="date"
                          required
                          value={reqForm.needed_by_date}
                          onChange={(e) =>
                            setReqForm({ ...reqForm, needed_by_date: e.target.value })
                          }
                        />
                      </div>
                      <div className="form-group">
                        <label>Max Price ₹/kg (optional)</label>
                        <input
                          type="number"
                          min={1}
                          step="any"
                          placeholder="Optional"
                          value={reqForm.max_price}
                          onChange={(e) =>
                            setReqForm({ ...reqForm, max_price: e.target.value })
                          }
                        />
                      </div>
                      <div className="form-group">
                        <label>Max Distance (km)</label>
                        <input
                          type="number"
                          required
                          min={1}
                          max={500}
                          value={reqForm.max_distance_km}
                          onChange={(e) =>
                            setReqForm({ ...reqForm, max_distance_km: e.target.value })
                          }
                        />
                      </div>
                    </div>
                    <button className="btn btn-primary" type="submit">
                      + Post Requirement
                    </button>
                  </form>
                </div>

                <div className="card" style={{ marginBottom: '1.1rem' }}>
                  <h3>{t.myRequirements}</h3>
                  {requirements.length === 0 ? (
                    <p style={{ color: '#52606d' }}>No requirements posted yet.</p>
                  ) : (
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Product</th>
                            <th>Needed Qty</th>
                            <th>By Date</th>
                            <th>Max Price</th>
                            <th>Max Dist</th>
                            <th>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {requirements.map((r) => (
                            <tr key={r.id}>
                              <td>
                                <strong>{r.product_name}</strong>
                              </td>
                              <td>{r.required_qty_kg} kg</td>
                              <td>{r.needed_by_date}</td>
                              <td>{r.max_price ? `₹${r.max_price}/kg` : 'Any'}</td>
                              <td>{r.max_distance_km} km</td>
                              <td>
                                <div style={{ display: 'flex', gap: '0.35rem' }}>
                                  <button
                                    className="btn btn-primary btn-sm"
                                    onClick={() => {
                                      setSelectedReqId(r.id);
                                      setMatchMode('individual');
                                      setPage('matches');
                                    }}
                                  >
                                    🤖 {t.findMatches}
                                  </button>
                                  <button
                                    className="btn btn-danger btn-sm"
                                    onClick={() => handleDeleteRequirement(r.id)}
                                  >
                                    Delete
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div>
                  <h3>My Placed Orders</h3>
                  {orders.length === 0 ? (
                    <div className="card">No orders placed yet.</div>
                  ) : (
                    orders.map(renderOrderCard)
                  )}
                </div>
              </>
            )}
          </div>
        )}

        {/* MATCHES */}
        {page === 'matches' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">🤖 AI Farmer–Buyer Matches</h2>
              <div className="tabs">
                <button
                  className={`tab-btn ${matchMode === 'individual' ? 'active' : ''}`}
                  onClick={() => setMatchMode('individual')}
                >
                  {t.individualMode}
                </button>
                <button
                  className={`tab-btn ${matchMode === 'bulk' ? 'active' : ''}`}
                  onClick={() => setMatchMode('bulk')}
                >
                  {t.bulkMode}
                </button>
              </div>
            </div>

            <div className="card" style={{ marginBottom: '1rem' }}>
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label>Select Buyer Requirement</label>
                <select
                  value={selectedReqId ? String(selectedReqId) : ''}
                  onChange={(e) => setSelectedReqId(Number(e.target.value))}
                >
                  {allRequirements.map((r) => (
                    <option key={r.id} value={String(r.id)}>
                      #{r.id} — {r.buyer_name} ({r.village_city}): {r.required_qty_kg} kg{' '}
                      {r.product_name} within {r.max_distance_km} km (by {r.needed_by_date})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {matchData && (
              <>
                {matchMode === 'individual' && matchData.bulk_recommended && (
                  <div className="bulk-banner">
                    <strong>
                      No single farmer has {matchData.requirement.required_qty_kg} kg of{' '}
                      {matchData.requirement.product_name} alone ({matchData.eligible_partial_count}{' '}
                      nearby farmers have partial stock).
                    </strong>
                    <div style={{ marginTop: '0.55rem' }}>
                      <button
                        className="btn btn-primary btn-sm"
                        onClick={() => setMatchMode('bulk')}
                      >
                        Switch to Bulk Mode to Combine Farmers →
                      </button>
                    </div>
                  </div>
                )}

                {matchMode === 'bulk' && matchData.bulk_plan && (
                  <div className="bulk-banner">
                    <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem' }}>
                      <div>
                        <div style={{ fontSize: '0.85rem', fontWeight: 700, color: '#1b5e20' }}>
                          AGGREGATED BULK FULFILMENT PLAN
                        </div>
                        <div style={{ fontSize: '1.08rem', fontWeight: 800, margin: '0.25rem 0' }}>
                          {matchData.bulk_plan.breakdown_text}
                        </div>
                        <div style={{ fontSize: '0.9rem', color: '#2f3e46' }}>
                          Fulfilment: <strong>{matchData.bulk_plan.fulfillment_pct}%</strong> •
                          Combined Avg Distance: <strong>{matchData.bulk_plan.avg_distance_km} km</strong> •
                          Est. Total Cost: <strong>₹{matchData.bulk_plan.total_cost}</strong>
                        </div>
                      </div>
                      {matchData.bulk_plan.allocations.length > 0 && (
                        <button className="btn btn-primary" onClick={handleConfirmBulkOrder}>
                          ✓ {t.confirmBulkOrder} ({matchData.bulk_plan.farmer_count} farmers)
                        </button>
                      )}
                    </div>
                  </div>
                )}

                {matchData.matches.length === 0 ? (
                  <div className="card">
                    No matching farmers found within {matchData.requirement.max_distance_km} km
                    matching product, date, and budget filters.
                  </div>
                ) : (
                  <div className="grid-2">
                    {matchData.matches.map((m, idx) => (
                      <div className="card" key={`${m.listing_id}-${idx}`}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '0.5rem' }}>
                          <div>
                            <span className="badge badge-green">Rank #{idx + 1}</span>
                            <h3 style={{ margin: '0.35rem 0 0.15rem' }}>{m.farmer_name}</h3>
                            <div style={{ fontSize: '0.86rem', color: '#52606d' }}>
                              📍 {m.farmer_location} • 📞 {m.farmer_phone}
                            </div>
                          </div>
                          <div className="score-circle">Score {m.score}/100</div>
                        </div>

                        <p style={{ margin: '0.65rem 0', fontWeight: 500 }}>
                          💡 <em>{m.explanation}</em>
                        </p>

                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', marginBottom: '0.75rem' }}>
                          <span className="badge badge-blue">Dist {m.score_breakdown.distance}/40</span>
                          <span className="badge badge-green">Qty {m.score_breakdown.quantity}/30</span>
                          <span className="badge badge-amber">Avail {m.score_breakdown.availability}/20</span>
                          <span className="badge badge-purple">Price {m.score_breakdown.price}/10</span>
                        </div>

                        {matchMode === 'individual' ? (
                          <button
                            className="btn btn-primary btn-sm"
                            onClick={() => handleConfirmIndividualOrder(m)}
                          >
                            ✓ {t.confirmOrder} ({matchData.requirement.required_qty_kg} kg)
                          </button>
                        ) : (
                          <div style={{ fontWeight: 700, color: '#1b5e20' }}>
                            Allocated: {m.allocated_kg} kg — Subtotal ₹{m.subtotal}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* MAP */}
        {page === 'map' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">🗺️ {t.mapTitle}</h2>
              <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontWeight: 600 }}>
                <input
                  type="checkbox"
                  checked={showAiPairs}
                  onChange={(e) => setShowAiPairs(e.target.checked)}
                />
                Show Top AI Matches (dashed blue)
              </label>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.75rem' }}>
              <span className="badge badge-green">● Green Marker: Farmer</span>
              <span className="badge badge-blue">● Blue Marker: Buyer</span>
              <span className="badge badge-green">━━ Solid Green Line: Confirmed Order</span>
              <span className="badge badge-blue">┅┅ Dashed Blue Line: AI Match</span>
            </div>

            <div className="card" style={{ marginBottom: '1rem' }}>
              <NetworkMap mapData={mapData} showAiMatches={showAiPairs} />
            </div>

            {mapData && (
              <div className="card">
                <h4>Active Orders &amp; Matched Routes ({mapData.pairs.length})</h4>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Type</th>
                        <th>Farmer</th>
                        <th>Buyer</th>
                        <th>Product</th>
                        <th>Distance</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {mapData.pairs.slice(0, 12).map((p) => (
                        <tr key={p.id}>
                          <td>
                            <span className={`badge ${p.type === 'order' ? 'badge-green' : 'badge-blue'}`}>
                              {p.type === 'order' ? 'Order' : 'AI Match'}
                            </span>
                          </td>
                          <td>{p.farmer_name}</td>
                          <td>{p.buyer_name}</td>
                          <td>{p.product_name} ({p.quantity_kg} kg)</td>
                          <td><strong>{p.distance_km} km</strong></td>
                          <td>{p.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ORDERS */}
        {page === 'orders' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">📦 {t.ordersTitle}</h2>
              {user && (
                <div className="tabs">
                  <button
                    className={`tab-btn ${orderScope === 'mine' ? 'active' : ''}`}
                    onClick={() => setOrderScope('mine')}
                  >
                    My Orders
                  </button>
                  <button
                    className={`tab-btn ${orderScope === 'all' ? 'active' : ''}`}
                    onClick={() => setOrderScope('all')}
                  >
                    All Platform Orders
                  </button>
                </div>
              )}
            </div>

            {orders.length === 0 ? (
              <div className="card">No orders found for this view.</div>
            ) : (
              orders.map(renderOrderCard)
            )}
          </div>
        )}

        {/* METRICS */}
        {page === 'metrics' && (
          <div>
            <div className="page-header">
              <h2 className="page-title">📊 {t.metricsTitle}</h2>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button className="btn btn-outline" onClick={loadMetrics}>
                  ↻ Refresh Metrics
                </button>
                <button className="btn btn-primary" onClick={handleRunTests}>
                  ▶ {t.runTests}
                </button>
              </div>
            </div>

            {metrics && (
              <>
                <div className="grid-3" style={{ marginBottom: '1.1rem' }}>
                  <div className="card">
                    <h4>Matching Accuracy / Relevance</h4>
                    <div className="metric-val">{metrics.matching_accuracy_pct}%</div>
                    <small style={{ color: '#52606d' }}>
                      {metrics.top3_relevant}/{metrics.top3_evaluated} top-3 matches within
                      buyer&apos;s max distance &amp; product-correct
                    </small>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${metrics.matching_accuracy_pct}%` }}
                      />
                    </div>
                  </div>

                  <div className="card">
                    <h4>Order-Processing Success Rate</h4>
                    <div className="metric-val">{metrics.order_success_rate_pct}%</div>
                    <small style={{ color: '#52606d' }}>
                      Accepted/Dispatched/Delivered out of {metrics.total_orders} total orders
                    </small>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${metrics.order_success_rate_pct}%` }}
                      />
                    </div>
                  </div>

                  <div className="card">
                    <h4>Average API Response Time</h4>
                    <div className="metric-val">{metrics.avg_api_response_ms} ms</div>
                    <small style={{ color: '#52606d' }}>
                      Measured via FastAPI middleware across {metrics.api_calls_measured} requests
                    </small>
                  </div>

                  <div className="card">
                    <h4>Location Calculation Accuracy</h4>
                    <div className="metric-val">{metrics.location_accuracy_pct}%</div>
                    <small style={{ color: '#52606d' }}>
                      Geodesic error: {metrics.location_error_pct}% | Spherical error:{' '}
                      {metrics.spherical_error_pct}% (vs Geopy)
                    </small>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${metrics.location_accuracy_pct}%` }}
                      />
                    </div>
                  </div>

                  <div className="card">
                    <h4>Transport Distance Reduction</h4>
                    <div className="metric-val">{metrics.distance_reduction_pct}%</div>
                    <small style={{ color: '#52606d' }}>
                      AI avg {metrics.avg_ai_distance_km} km vs farthest baseline{' '}
                      {metrics.avg_baseline_distance_km} km
                    </small>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${metrics.distance_reduction_pct}%` }}
                      />
                    </div>
                  </div>
                </div>

                <div className="card" style={{ marginBottom: '1.1rem' }}>
                  <h4>Haversine vs Geopy Reference Verification (Tamil Nadu Corridor)</h4>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Route Pair</th>
                          <th>Our Haversine (km)</th>
                          <th>Geopy Geodesic (km)</th>
                          <th>Error (%)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {metrics.location_comparisons.map((row) => (
                          <tr key={row.pair}>
                            <td>{row.pair}</td>
                            <td>{row.haversine_km} km</td>
                            <td>{row.geopy_geodesic_km} km</td>
                            <td>{row.error_pct}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )}

            {testResults && (
              <div className="card">
                <div className="page-header" style={{ marginBottom: '0.6rem' }}>
                  <h3 style={{ margin: 0 }}>
                    Automated Scenario Test Results ({testResults.passed_count}/
                    {testResults.total_count} Passed)
                  </h3>
                  <span
                    className={`badge ${testResults.all_passed ? 'badge-green' : 'badge-amber'}`}
                  >
                    {testResults.all_passed ? 'ALL PASS' : 'PARTIAL'}
                  </span>
                </div>
                <div className="grid-2">
                  {testResults.results.map((tc) => (
                    <div
                      key={tc.id}
                      className="card"
                      style={{
                        borderColor: tc.passed ? '#2e7d32' : '#c62828',
                        background: tc.passed ? '#f7fbf6' : '#fff5f5',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <strong>
                          Case #{tc.id}: {tc.name}
                        </strong>
                        <span className={`badge ${tc.passed ? 'badge-green' : 'badge-amber'}`}>
                          {tc.passed ? 'PASS' : 'FAIL'}
                        </span>
                      </div>
                      <p style={{ margin: '0.45rem 0 0', fontSize: '0.88rem', color: '#334e68' }}>
                        {tc.details}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </main>

      <footer className="footer">{t.footer}</footer>

      {toast && <div className={`toast ${toast.type}`}>{toast.message}</div>}
    </div>
  );
}
