const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(
  /\/+$/,
  ''
);

export function getToken() {
  return localStorage.getItem('agrilink_token') || '';
}

export function setAuthSession(token, user) {
  if (token) {
    localStorage.setItem('agrilink_token', token);
    localStorage.setItem('agrilink_user', JSON.stringify(user));
  } else {
    localStorage.removeItem('agrilink_token');
    localStorage.removeItem('agrilink_user');
  }
}

export function getStoredUser() {
  try {
    const raw = localStorage.getItem('agrilink_user');
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export async function apiRequest(path, options = {}) {
  const token = getToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!res.ok) {
    const msg =
      (data && (data.detail || data.message)) ||
      `Request failed (${res.status})`;
    throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
  }
  return data;
}
