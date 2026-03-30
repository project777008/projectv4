// ════════════════════════════════════════════════════════════
//  api.js — All HTTP calls to Flask backend (Railway)
//  Security: X-User-Id header injected here centrally.
//  URL: reads API_BASE from config.js (never hardcoded here).
// ════════════════════════════════════════════════════════════

// ─── Core fetch wrapper ────────────────────────────────────
// All backend calls go through here.
// Automatically attaches:
//   - Content-Type: application/json
//   - X-User-Id: current user's ID (identity header)
// Returns parsed JSON or throws a readable error.
async function apiFetch(path, options = {}) {
  const userId = window._currentUserId || '';

  const headers = {
    'Content-Type': 'application/json',
    ...(userId ? { 'X-User-Id': userId } : {}),
    ...(options.headers || {})
  };

  const url = `${API_BASE}${path}`;
  devLog(`API ${options.method || 'GET'} → ${url}`);

  let res;
  try {
    res = await fetch(url, { ...options, headers });
  } catch (networkErr) {
    // Network-level failure (server down, CORS blocked, no internet)
    throw new Error('Cannot reach backend. Check Railway deployment and ALLOWED_ORIGIN.');
  }

  let data;
  try {
    data = await res.json();
  } catch {
    throw new Error(`Server returned non-JSON response (status ${res.status})`);
  }

  if (!res.ok) {
    // Use server's message if available, otherwise status text
    throw new Error(data?.message || `Request failed (${res.status})`);
  }

  devLog(`API response:`, data);
  return data;
}

// ─── Convenience methods ───────────────────────────────────
const api = {

  // ── ADMIN ──────────────────────────────────────────────
  createUser(name, role, dept) {
    return apiFetch('/api/admin/create-user', {
      method: 'POST',
      body: JSON.stringify({ name, role, dept })
    });
  },

  getAllUsers() {
    return apiFetch('/api/admin/users');
  },

  changePassword(currentPassword, newPassword) {
    return apiFetch('/api/admin/change-password', {
      method: 'POST',
      body: JSON.stringify({ currentPassword, newPassword })
    });
  },

  // ── DOCUMENT (PDF) ─────────────────────────────────────
  // Returns the full URL to download the PDF — opened in new tab
  getDocumentUrl(reqId) {
    const userId = window._currentUserId || '';
    // PDF download is a GET with header — use fetch + blob for cross-origin
    return apiFetch(`/api/document/${reqId}`);
  },

  // Downloads OD PDF by opening a fetch-blob window
  async downloadDocument(reqId) {
    const userId = window._currentUserId || '';
    const url    = `${API_BASE}/api/document/${reqId}`;

    devLog('Downloading PDF:', url);

    let res;
    try {
      res = await fetch(url, {
        headers: { 'X-User-Id': userId }
      });
    } catch {
      throw new Error('Cannot reach backend to download document.');
    }

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.message || 'Download failed');
    }

    const blob = await res.blob();
    const link = document.createElement('a');
    link.href     = URL.createObjectURL(blob);
    link.download = `OD_Certificate_${reqId}.pdf`;
    link.click();
    URL.revokeObjectURL(link.href);
  },

  // ── HEALTH ─────────────────────────────────────────────
  health() {
    return apiFetch('/api/health');
  }
};
