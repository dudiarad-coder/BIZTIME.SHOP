"""
Tests for two backend features (iteration 7):
1. Team size limit: max 5 users per workspace (owner + 4 members) → 403
2. 3-day pre-due friendly reminder in run_overdue_scan
Plus regression: PayPal admin-only restriction, basic CRUD, overdue scan behavior.
"""
import os
import uuid
import pytest
import requests
from datetime import datetime, timezone, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')

BASE_URL = os.environ['REACT_APP_BACKEND_URL'].rstrip('/') if os.environ.get('REACT_APP_BACKEND_URL') else "https://biztime-preview.preview.emergentagent.com"
API = f"{BASE_URL}/api"

MONGO_URL = os.environ['MONGO_URL']
DB_NAME = os.environ['DB_NAME']
_client = MongoClient(MONGO_URL)
_db = _client[DB_NAME]

ADMIN_EMAIL = "admin@biztime.com"
ADMIN_PASSWORD = "Admin123!"
WORKER_EMAIL = "worker@biztime.com"
WORKER_PASSWORD = "Worker123!"


# ---------- Fixtures ----------
@pytest.fixture(scope="module")
def admin_session():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def worker_session():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": WORKER_EMAIL, "password": WORKER_PASSWORD})
    assert r.status_code == 200, f"worker login failed: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="module")
def admin_user():
    u = _db.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0})
    assert u is not None
    return u


# ============================================================
# 1. Baseline check
# ============================================================
class TestBaseline:
    def test_current_team_has_owner_plus_one_member(self, admin_session):
        r = admin_session.get(f"{API}/team")
        assert r.status_code == 200
        members = r.json()
        assert len(members) == 2, f"expected 2 users, got {len(members)}: {[m['email'] for m in members]}"
        emails = {m["email"] for m in members}
        assert ADMIN_EMAIL in emails
        assert WORKER_EMAIL in emails


# ============================================================
# 2. Team size limit (max 5 = owner + 4 members)
# ============================================================
class TestTeamSizeLimit:
    def test_team_limit_enforced_at_6th_user(self, admin_session):
        """
        Starting state: 1 owner + 1 member (worker) = 2 users.
        Add 3 more (workers 5th → limit reached). 4th addition (6th total) → 403.
        """
        created_ids = []
        try:
            # Add 3 new members → total 5 users (1 owner + 4 members)
            for i in range(3):
                email = f"TEST_limit_{uuid.uuid4().hex[:8]}@example.com"
                r = admin_session.post(f"{API}/team", json={
                    "name": f"TEST Limit {i+1}", "email": email,
                    "password": "Test1234!", "role": "member"
                })
                assert r.status_code == 200, f"member {i+1} create failed: {r.status_code} {r.text}"
                created_ids.append(r.json()["user_id"])

            # Verify workspace now has 5 users
            listing = admin_session.get(f"{API}/team").json()
            assert len(listing) == 5, f"expected 5 users, got {len(listing)}"

            # Attempt to add 6th user → must fail with 403
            r = admin_session.post(f"{API}/team", json={
                "name": "TEST Limit Overflow",
                "email": f"TEST_overflow_{uuid.uuid4().hex[:8]}@example.com",
                "password": "Test1234!", "role": "member"
            })
            assert r.status_code == 403, f"expected 403 for 6th user, got {r.status_code}: {r.text}"
            detail = r.json().get("detail", "").lower()
            assert "limit" in detail, f"detail must mention 'limit', got: {detail}"
        finally:
            # Cleanup: remove all created members
            for mid in created_ids:
                admin_session.delete(f"{API}/team/{mid}")
            # Sanity: back to 2 users
            after = admin_session.get(f"{API}/team").json()
            assert len(after) == 2, f"cleanup failed: {len(after)} users remain"


# ============================================================
# 3. 3-day pre-due reminder logic
# ============================================================
class TestPreDueReminder:
    def _insert_fake_invoice(self, admin_user, client_id, days_from_now=3):
        """Insert an invoice with due_date exactly N days from now (UTC 00:00)."""
        now = datetime.now(timezone.utc)
        target = (now + timedelta(days=days_from_now)).replace(hour=12, minute=0, second=0, microsecond=0)
        inv = {
            "invoice_id": f"inv_{uuid.uuid4().hex[:12]}",
            "invoice_number": f"PRE-TEST-{uuid.uuid4().hex[:6].upper()}",
            "user_id": admin_user["user_id"],
            "client_id": client_id,
            "project_id": None,
            "amount": 100.0,
            "currency": "ILS",
            "status": "sent",
            "items": [{"description": "test", "amount": 100}],
            "due_date": target.isoformat(),
            "issue_date": now.isoformat(),
            "created_at": now,
            "updated_at": now,
        }
        _db.invoices.insert_one(inv)
        return inv["invoice_id"]

    def test_pre_due_scan_with_smtp_broken(self, admin_session, admin_user):
        """
        SMTP creds are broken (535 error). Behaviour must be:
        - Scan returns 200 with pre_due_sent counter (0 because SMTP send raises).
        - Invoice remains WITHOUT pre_due_sent flag (retry next scan).
        """
        # Find an existing client with email
        client = _db.clients.find_one(
            {"user_id": admin_user["user_id"], "email": {"$exists": True, "$ne": ""}},
            {"_id": 0}
        )
        assert client is not None, "need at least one client with email"

        invoice_id = self._insert_fake_invoice(admin_user, client["client_id"], days_from_now=3)

        try:
            # Trigger scan
            r = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r.status_code == 200, r.text
            data = r.json()
            assert "pre_due_sent" in data, f"response missing pre_due_sent counter: {data}"
            assert isinstance(data["pre_due_sent"], int)
            assert "marked_overdue" in data
            assert "alerts_sent" in data

            # Fetch invoice from DB
            inv = _db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
            assert inv is not None

            smtp_ok = data["pre_due_sent"] >= 1
            if smtp_ok:
                # SMTP worked - flag must be set
                assert inv.get("pre_due_sent") is True, \
                    f"pre_due_sent counter={data['pre_due_sent']} but flag not set on invoice"
                assert inv.get("pre_due_sent_at"), "pre_due_sent_at should be set"
            else:
                # SMTP failed (expected in this env) - flag must NOT be set
                assert not inv.get("pre_due_sent"), \
                    f"SMTP failed but pre_due_sent flag was set (should retry next scan): {inv.get('pre_due_sent')}"

            # Second scan behavior
            r2 = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r2.status_code == 200
            data2 = r2.json()
            if smtp_ok:
                # If SMTP worked, second scan should not re-send this invoice
                # (flag already True). We can't easily assert on counter because other
                # workspaces may have pre-due invoices too. Instead, verify flag stays.
                inv2 = _db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
                assert inv2.get("pre_due_sent") is True
                # pre_due_sent_at should not have changed
                assert inv2.get("pre_due_sent_at") == inv.get("pre_due_sent_at")
            else:
                # SMTP failing - re-scan should still return 200 and not set flag
                assert data2["pre_due_sent"] == 0 or data2["pre_due_sent"] == data["pre_due_sent"]
                inv2 = _db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
                assert not inv2.get("pre_due_sent")
        finally:
            _db.invoices.delete_one({"invoice_id": invoice_id})

    def test_pre_due_scan_skips_invoice_without_due_date_in_window(self, admin_session, admin_user):
        """Invoice with due_date 10 days out should NOT trigger pre-due reminder."""
        client = _db.clients.find_one(
            {"user_id": admin_user["user_id"], "email": {"$exists": True, "$ne": ""}},
            {"_id": 0}
        )
        invoice_id = self._insert_fake_invoice(admin_user, client["client_id"], days_from_now=10)
        try:
            r = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r.status_code == 200
            inv = _db.invoices.find_one({"invoice_id": invoice_id}, {"_id": 0})
            # 10 days out should never get flag set
            assert not inv.get("pre_due_sent"), "invoice due in 10 days should NOT be flagged"
            # And its status should still be 'sent' (not overdue)
            assert inv["status"] == "sent"
        finally:
            _db.invoices.delete_one({"invoice_id": invoice_id})


# ============================================================
# 4. Regression: PayPal admin-only (billing/subscribe → 403 for members)
# ============================================================
class TestBillingSubscribeMember403:
    def test_worker_cannot_subscribe(self, worker_session):
        r = worker_session.post(f"{API}/billing/subscribe", json={
            "plan_key": "pro_monthly", "origin_url": "https://example.com"
        })
        assert r.status_code == 403, f"expected 403, got {r.status_code}: {r.text}"
        detail = r.json().get("detail", "")
        assert "Only the workspace owner" in detail or "owner" in detail.lower(), \
            f"expected owner-only message, got: {detail}"


# ============================================================
# 5. Regression: basic CRUD for admin returns 200
# ============================================================
class TestBasicCRUDRegression:
    def test_get_projects(self, admin_session):
        r = admin_session.get(f"{API}/projects")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_clients(self, admin_session):
        r = admin_session.get(f"{API}/clients")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_invoices(self, admin_session):
        r = admin_session.get(f"{API}/invoices")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_dashboard_stats(self, admin_session):
        r = admin_session.get(f"{API}/dashboard/stats")
        assert r.status_code == 200
        data = r.json()
        for k in ("total_projects", "total_clients", "total_invoices", "total_revenue"):
            assert k in data


# ============================================================
# 6. Regression: overdue scan still marks past-due invoices
# ============================================================
class TestOverdueScanRegression:
    def test_scan_marks_past_due_invoice(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_RegOverdueCli"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 111.0, "currency": "ILS",
            "due_date": "2020-01-01T00:00:00+00:00"
        }).json()
        invoice_id = inv["invoice_id"]
        admin_session.put(f"{API}/invoices/{invoice_id}", json={"status": "sent"})
        try:
            r = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r.status_code == 200
            data = r.json()
            assert "marked_overdue" in data and data["marked_overdue"] >= 1
            assert "alerts_sent" in data
            assert "pre_due_sent" in data

            invs = admin_session.get(f"{API}/invoices").json()
            our = next(i for i in invs if i["invoice_id"] == invoice_id)
            assert our["status"] == "overdue"
        finally:
            admin_session.delete(f"{API}/invoices/{invoice_id}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")
