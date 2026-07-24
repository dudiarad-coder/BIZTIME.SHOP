"""
BizTime - Emergent Google Auth flow tests.
Simulates a Google-authenticated user by inserting user + session directly into MongoDB
(per /app/auth_testing.md playbook), then verifies backend auth endpoints:
  - GET /api/auth/me via Bearer header
  - GET /api/auth/me via session_token cookie
  - POST /api/auth/google-session with invalid session_id returns 401 (not 500)
  - Simulated trial user can access protected endpoints (/api/projects, /api/billing/plans, /api/billing/status)
"""
import os
import time
import subprocess
import pytest
import requests
from datetime import datetime, timezone, timedelta

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://biztime-preview.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"
DB_NAME = "test_database"  # from /app/backend/.env


def _mongo_eval(js: str) -> str:
    """Run a mongosh eval command and return stdout."""
    r = subprocess.run(
        ["mongosh", "--quiet", "--eval", js],
        capture_output=True, text=True, timeout=15
    )
    if r.returncode != 0:
        raise RuntimeError(f"mongosh failed: {r.stderr}")
    return r.stdout.strip()


@pytest.fixture(scope="module")
def google_test_user():
    """
    Insert a simulated Google-authenticated user + session token into MongoDB.
    Yields dict with keys: user_id, session_token, email
    Cleans up after tests complete.
    """
    ts = int(time.time() * 1000)
    user_id = f"test-google-user-{ts}"
    session_token = f"test_google_session_{ts}"
    email = f"test.google.{ts}@example.com"
    trial_ends = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    expires_at = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()

    js = f"""
    use('{DB_NAME}');
    db.users.insertOne({{
        user_id: '{user_id}',
        email: '{email}',
        name: 'Test Google User',
        picture: 'https://via.placeholder.com/150',
        role: 'user',
        language: 'he',
        plan: 'trial',
        trial_ends_at: '{trial_ends}',
        created_at: new Date()
    }});
    db.user_sessions.insertOne({{
        user_id: '{user_id}',
        session_token: '{session_token}',
        expires_at: new Date('{expires_at}'),
        created_at: new Date()
    }});
    print('OK');
    """
    _mongo_eval(js)

    yield {"user_id": user_id, "session_token": session_token, "email": email}

    # Teardown
    cleanup = f"""
    use('{DB_NAME}');
    db.users.deleteOne({{user_id: '{user_id}'}});
    db.user_sessions.deleteMany({{user_id: '{user_id}'}});
    print('cleaned');
    """
    try:
        _mongo_eval(cleanup)
    except Exception as e:
        print(f"Cleanup failed (non-fatal): {e}")


# ---------- /api/auth/me via Bearer header ----------
class TestGoogleAuthMe:
    def test_auth_me_via_bearer_header(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
        data = r.json()
        assert data["user_id"] == google_test_user["user_id"]
        assert data["email"] == google_test_user["email"]
        assert data["name"] == "Test Google User"
        assert "password" not in data

    def test_auth_me_via_cookie(self, google_test_user):
        token = google_test_user["session_token"]
        s = requests.Session()
        s.cookies.set("session_token", token, domain=BASE_URL.replace("https://", "").replace("http://", ""))
        r = s.get(f"{API}/auth/me")
        assert r.status_code == 200, f"Cookie auth failed: {r.status_code} {r.text}"
        data = r.json()
        assert data["user_id"] == google_test_user["user_id"]

    def test_auth_me_invalid_bearer_returns_401(self):
        r = requests.get(f"{API}/auth/me", headers={"Authorization": "Bearer nonexistent_token_xyz_123"})
        assert r.status_code == 401


# ---------- POST /api/auth/google-session invalid session_id ----------
class TestGoogleSessionExchange:
    def test_google_session_invalid_session_id_returns_401(self):
        """Invalid session_id must return 401 (not 500) since backend calls Emergent auth API"""
        r = requests.post(f"{API}/auth/google-session",
                          json={"session_id": "invalid_session_id_xyz_test_123"})
        # Should be 401 (invalid) not 500 (server error). 400 is also acceptable if session_id validation fails first.
        assert r.status_code == 401, f"Expected 401 for invalid session_id, got {r.status_code}: {r.text}"

    def test_google_session_missing_session_id_returns_400(self):
        r = requests.post(f"{API}/auth/google-session", json={})
        assert r.status_code == 400


# ---------- Trial user can access protected endpoints ----------
class TestGoogleUserTrialAccess:
    def test_projects_endpoint_accessible(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/projects", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, f"Projects list failed: {r.status_code} {r.text}"
        assert isinstance(r.json(), list)

    def test_billing_plans_endpoint(self, google_test_user):
        # /api/billing/plans is public, but should still work with auth
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/billing/plans", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        data = r.json()
        assert "plans" in data
        assert data["trial_days"] == 3

    def test_billing_status_shows_trial(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/billing/status", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, f"Billing status failed: {r.status_code} {r.text}"
        data = r.json()
        assert data["plan"] == "trial"
        assert data["is_active"] is True
        # Trial should have ~3 days left (allow 2-3 depending on when computed)
        assert 1 <= data["trial_days_left"] <= 3, f"Expected 1-3 trial days, got {data['trial_days_left']}"

    def test_dashboard_stats_accessible(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/dashboard/stats", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        data = r.json()
        assert "total_projects" in data
        assert "total_clients" in data

    def test_clients_endpoint_accessible(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/clients", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_invoices_endpoint_accessible(self, google_test_user):
        token = google_test_user["session_token"]
        r = requests.get(f"{API}/invoices", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ---------- Regression: expired session ----------
class TestGoogleAuthEdgeCases:
    def test_expired_session_returns_401(self):
        """Insert an expired session and verify 401"""
        ts = int(time.time() * 1000)
        user_id = f"test-expired-user-{ts}"
        session_token = f"test_expired_session_{ts}"
        expired_at = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

        js = f"""
        use('{DB_NAME}');
        db.users.insertOne({{
            user_id: '{user_id}', email: 'expired.{ts}@example.com',
            name: 'Expired User', role: 'user', language: 'he',
            plan: 'trial', created_at: new Date()
        }});
        db.user_sessions.insertOne({{
            user_id: '{user_id}', session_token: '{session_token}',
            expires_at: new Date('{expired_at}'), created_at: new Date()
        }});
        print('OK');
        """
        _mongo_eval(js)
        try:
            r = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {session_token}"})
            assert r.status_code == 401, f"Expected 401 for expired session, got {r.status_code}"
        finally:
            _mongo_eval(f"use('{DB_NAME}'); db.users.deleteOne({{user_id:'{user_id}'}}); db.user_sessions.deleteMany({{user_id:'{user_id}'}});")
