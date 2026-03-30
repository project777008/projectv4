// ════════════════════════════════════════════════════════════
//  auth.js — Login, logout, session
//  Login uses Firebase Firestore directly (no backend call).
//  Session stored in memory only (window._currentUser).
// ════════════════════════════════════════════════════════════

// Session state — kept in memory, not localStorage
window._currentUser   = null;
window._currentUserId = null; // used by api.js for X-User-Id header

// Firestore unsubscribe handles (cleaned up on logout)
window._unsubPending  = null;
window._unsubTracking = null;
window._unsubHod      = null;

// ─── Boot ─────────────────────────────────────────────────
// Called on page load. Tests Firebase connection, then shows login.
async function boot() {
  try {
    await db.collection('users').limit(1).get();
    document.getElementById('fb-status-badge').classList.remove('connecting');
    document.getElementById('fb-status-text').textContent = 'Firebase Connected';
    devLog('Firebase connection OK');
  } catch (e) {
    document.getElementById('fb-status-badge').style.background = '#fde8e3';
    document.getElementById('fb-status-text').textContent = 'Firebase Error';
    devLog('Firebase connection FAILED:', e.message);
  }
  _hideOverlay();
}

function _hideOverlay() {
  const ov = document.getElementById('loading-overlay');
  ov.classList.add('hidden');
  setTimeout(() => { ov.style.display = 'none'; }, 500);
  document.getElementById('login-screen').style.display = 'flex';
}

// ─── Login ─────────────────────────────────────────────────
async function doLogin() {
  const id   = document.getElementById('login-id').value.trim();
  const pass = document.getElementById('login-pass').value;
  const err  = document.getElementById('login-error');
  const btn  = document.getElementById('login-btn');

  err.style.display = 'none';
  if (!id || !pass) { showError(err, 'Please fill in all fields.'); return; }

  btn.disabled    = true;
  btn.textContent = 'Signing in…';

  try {
    // Auth is done client-side via Firestore.
    // This is a prototype approach — passwords are stored plain-text.
    const snap = await db.collection('users').doc(id).get();

    if (!snap.exists) {
      showError(err, 'Invalid credentials.');
      return;
    }

    const user = snap.data();

    if (user.pass !== pass) {
      showError(err, 'Invalid credentials.');
      return;
    }

    // Store session in memory
    window._currentUser   = user;
    window._currentUserId = user.id; // api.js reads this for X-User-Id header

    document.getElementById('login-screen').style.display = 'none';
    mountApp();

  } catch (e) {
    showError(err, 'Connection error. Check your Firebase setup.');
    devLog('Login error:', e);
  } finally {
    btn.disabled    = false;
    btn.textContent = 'Sign In →';
  }
}

// ─── Logout ────────────────────────────────────────────────
function doLogout() {
  // Unsubscribe all Firestore listeners before clearing state
  if (window._unsubPending)  { window._unsubPending();  window._unsubPending  = null; }
  if (window._unsubTracking) { window._unsubTracking(); window._unsubTracking = null; }
  if (window._unsubHod)      { window._unsubHod();      window._unsubHod      = null; }

  window._currentUser   = null;
  window._currentUserId = null;

  document.getElementById('app').style.display          = 'none';
  document.getElementById('login-screen').style.display = 'flex';
  document.getElementById('login-id').value             = '';
  document.getElementById('login-pass').value           = '';

  devLog('User logged out');
}

// Enter key on password field
document.getElementById('login-pass').addEventListener('keydown', e => {
  if (e.key === 'Enter') doLogin();
});
