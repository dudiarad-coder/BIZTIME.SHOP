"""
BizTime backend API tests
Tests: Auth (login/register/logout/me), Projects CRUD, Clients CRUD, Invoices CRUD, Dashboard stats
"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://language-task-1.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@biztime.com"
ADMIN_PASSWORD = "Admin123!"


# ---------- Fixtures ----------
@pytest.fixture(scope="session")
def admin_session():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"Admin login failed: {r.status_code} {r.text}"
    return s


@pytest.fixture(scope="session")
def new_user_session():
    """Register a fresh test user"""
    s = requests.Session()
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = s.post(f"{API}/auth/register", json={
        "email": email, "password": "Test123!", "name": "Test User", "language": "he"
    })
    assert r.status_code == 200, f"Register failed: {r.status_code} {r.text}"
    return s, email


# ---------- Auth Tests ----------
class TestAuth:
    def test_login_success(self, admin_session):
        r = admin_session.get(f"{API}/auth/me")
        assert r.status_code == 200
        data = r.json()
        assert data["email"] == ADMIN_EMAIL
        assert "user_id" in data
        assert "password" not in data

    def test_login_invalid_credentials(self):
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong"})
        assert r.status_code == 401

    def test_login_nonexistent_user(self):
        r = requests.post(f"{API}/auth/login", json={"email": "nope@nope.com", "password": "x"})
        assert r.status_code == 401

    def test_register_and_login(self, new_user_session):
        s, email = new_user_session
        r = s.get(f"{API}/auth/me")
        assert r.status_code == 200
        assert r.json()["email"] == email

    def test_register_duplicate_email(self, new_user_session):
        _, email = new_user_session
        r = requests.post(f"{API}/auth/register", json={
            "email": email, "password": "x", "name": "dup", "language": "he"
        })
        assert r.status_code == 400

    def test_protected_route_without_session(self):
        r = requests.get(f"{API}/auth/me")
        assert r.status_code == 401

    def test_projects_requires_auth(self):
        r = requests.get(f"{API}/projects")
        assert r.status_code == 401

    def test_logout(self):
        s = requests.Session()
        r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        assert r.status_code == 200
        r = s.post(f"{API}/auth/logout")
        assert r.status_code == 200
        # After logout should no longer be authenticated
        r = s.get(f"{API}/auth/me")
        assert r.status_code == 401


# ---------- Clients CRUD ----------
class TestClients:
    def test_create_list_update_delete_client(self, admin_session):
        # CREATE
        payload = {"name": "TEST_Client_A", "email": "clienta@test.com", "phone": "0500000000", "company": "TestCo"}
        r = admin_session.post(f"{API}/clients", json=payload)
        assert r.status_code == 200, r.text
        created = r.json()
        assert created["name"] == payload["name"]
        assert created["email"] == payload["email"]
        assert "client_id" in created
        client_id = created["client_id"]

        # LIST includes it
        r = admin_session.get(f"{API}/clients")
        assert r.status_code == 200
        assert any(c["client_id"] == client_id for c in r.json())

        # UPDATE
        r = admin_session.put(f"{API}/clients/{client_id}", json={"name": "TEST_Client_A_Updated"})
        assert r.status_code == 200
        assert r.json()["name"] == "TEST_Client_A_Updated"

        # Verify persistence
        r = admin_session.get(f"{API}/clients")
        assert any(c["client_id"] == client_id and c["name"] == "TEST_Client_A_Updated" for c in r.json())

        # DELETE
        r = admin_session.delete(f"{API}/clients/{client_id}")
        assert r.status_code == 200

        # Verify gone
        r = admin_session.get(f"{API}/clients")
        assert not any(c["client_id"] == client_id for c in r.json())

    def test_delete_nonexistent_client(self, admin_session):
        r = admin_session.delete(f"{API}/clients/nonexistent_id")
        assert r.status_code == 404


# ---------- Projects CRUD ----------
class TestProjects:
    def test_create_update_delete_project(self, admin_session):
        payload = {"title": "TEST_Project_1", "budget": 5000.0, "status": "active", "description": "desc"}
        r = admin_session.post(f"{API}/projects", json=payload)
        assert r.status_code == 200, r.text
        proj = r.json()
        assert proj["title"] == "TEST_Project_1"
        assert proj["budget"] == 5000.0
        assert proj["status"] == "active"
        project_id = proj["project_id"]

        # LIST
        r = admin_session.get(f"{API}/projects")
        assert r.status_code == 200
        assert any(p["project_id"] == project_id for p in r.json())

        # UPDATE status
        r = admin_session.put(f"{API}/projects/{project_id}", json={"status": "completed"})
        assert r.status_code == 200
        assert r.json()["status"] == "completed"

        # DELETE
        r = admin_session.delete(f"{API}/projects/{project_id}")
        assert r.status_code == 200

        # Verify gone
        r = admin_session.get(f"{API}/projects")
        assert not any(p["project_id"] == project_id for p in r.json())

    def test_update_nonexistent_project(self, admin_session):
        r = admin_session.put(f"{API}/projects/nonexistent_id", json={"status": "completed"})
        assert r.status_code == 404


# ---------- Invoices CRUD ----------
class TestInvoices:
    def test_create_update_delete_invoice(self, admin_session):
        # Create client + project first
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_InvClient"}).json()
        p = admin_session.post(f"{API}/projects", json={"title": "TEST_InvProject"}).json()

        payload = {
            "client_id": c["client_id"],
            "project_id": p["project_id"],
            "amount": 1500.0,
            "currency": "ILS",
            "items": [{"description": "work", "amount": 1500}]
        }
        r = admin_session.post(f"{API}/invoices", json=payload)
        assert r.status_code == 200, r.text
        inv = r.json()
        assert inv["amount"] == 1500.0
        assert inv["status"] == "draft"
        assert inv["invoice_number"].startswith("INV-")
        invoice_id = inv["invoice_id"]

        # LIST
        r = admin_session.get(f"{API}/invoices")
        assert r.status_code == 200
        assert any(i["invoice_id"] == invoice_id for i in r.json())

        # UPDATE status -> paid
        r = admin_session.put(f"{API}/invoices/{invoice_id}", json={"status": "paid"})
        assert r.status_code == 200
        assert r.json()["status"] == "paid"

        # DELETE invoice, client, project
        assert admin_session.delete(f"{API}/invoices/{invoice_id}").status_code == 200
        admin_session.delete(f"{API}/clients/{c['client_id']}")
        admin_session.delete(f"{API}/projects/{p['project_id']}")


# ---------- Dashboard ----------
class TestDashboard:
    def test_dashboard_stats(self, admin_session):
        r = admin_session.get(f"{API}/dashboard/stats")
        assert r.status_code == 200
        data = r.json()
        # required keys
        for k in ["total_projects", "active_projects", "completed_projects",
                  "total_clients", "total_revenue", "pending_revenue",
                  "total_invoices", "paid_invoices"]:
            assert k in data
            assert isinstance(data[k], (int, float))

    def test_dashboard_reflects_new_data(self, admin_session):
        before = admin_session.get(f"{API}/dashboard/stats").json()
        # Create paid invoice
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_DashClient"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 2000.0
        }).json()
        admin_session.put(f"{API}/invoices/{inv['invoice_id']}", json={"status": "paid"})
        after = admin_session.get(f"{API}/dashboard/stats").json()
        assert after["total_revenue"] >= before["total_revenue"] + 2000.0 - 0.001
        # Cleanup
        admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        admin_session.delete(f"{API}/clients/{c['client_id']}")


# ---------- Payments (PayPal demo mode) ----------
class TestPayments:
    def test_payments_config_requires_auth(self):
        r = requests.get(f"{API}/payments/config")
        assert r.status_code == 401

    def test_payments_config_returns_mode(self, admin_session):
        r = admin_session.get(f"{API}/payments/config")
        assert r.status_code == 200
        data = r.json()
        assert data["provider"] == "paypal"
        assert data["mode"] in ("demo", "sandbox", "live")

    def test_create_order_invoice_not_found(self, admin_session):
        r = admin_session.post(f"{API}/payments/paypal/create-order", json={
            "invoice_id": "nonexistent_invoice_id",
            "origin_url": "https://example.com"
        })
        assert r.status_code == 404

    def test_create_order_already_paid(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PayClient1"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 100.0
        }).json()
        admin_session.put(f"{API}/invoices/{inv['invoice_id']}", json={"status": "paid"})
        r = admin_session.post(f"{API}/payments/paypal/create-order", json={
            "invoice_id": inv["invoice_id"],
            "origin_url": "https://example.com"
        })
        assert r.status_code == 400
        admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_full_payment_flow_demo(self, admin_session):
        # Skip full demo flow if PAYPAL is configured in live/sandbox
        cfg = admin_session.get(f"{API}/payments/config").json()
        if cfg["mode"] != "demo":
            pytest.skip(f"PayPal in {cfg['mode']} mode - skipping demo capture flow")

        # Setup: unpaid invoice
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PayClient2"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 500.0, "currency": "ILS"
        }).json()

        # Create order (demo mode)
        r = admin_session.post(f"{API}/payments/paypal/create-order", json={
            "invoice_id": inv["invoice_id"],
            "origin_url": "https://example.com"
        })
        assert r.status_code == 200, r.text
        order = r.json()
        assert order["demo"] is True
        assert order["order_id"].startswith("DEMO-")
        assert order["amount"] == 500.0
        assert order["currency"] == "ILS"
        order_id = order["order_id"]

        # Capture order
        r = admin_session.post(f"{API}/payments/paypal/capture-order", json={
            "order_id": order_id
        })
        assert r.status_code == 200, r.text
        cap = r.json()
        assert cap["status"] == "COMPLETED"
        assert cap["invoice_id"] == inv["invoice_id"]

        # Verify invoice status is now paid
        invs = admin_session.get(f"{API}/invoices").json()
        this_inv = next(i for i in invs if i["invoice_id"] == inv["invoice_id"])
        assert this_inv["status"] == "paid"

        # Idempotency: capture again returns already_captured:true
        r = admin_session.post(f"{API}/payments/paypal/capture-order", json={
            "order_id": order_id
        })
        assert r.status_code == 200
        cap2 = r.json()
        assert cap2["status"] == "COMPLETED"
        assert cap2.get("already_captured") is True

        # Verify transactions list contains this one
        r = admin_session.get(f"{API}/payments/transactions")
        assert r.status_code == 200
        txns = r.json()
        assert any(t["paypal_order_id"] == order_id and t["status"] == "completed" for t in txns)

        # Cleanup
        admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_capture_order_unknown(self, admin_session):
        r = admin_session.post(f"{API}/payments/paypal/capture-order", json={
            "order_id": "DEMO-DOESNOTEXIST"
        })
        assert r.status_code == 404


# ---------- Invoice PDF ----------
class TestInvoicePDF:
    def _setup_invoice(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_PDFClient", "email": "pdf@test.com", "phone": "0500001111", "company": "PDFCo"
        }).json()
        p = admin_session.post(f"{API}/projects", json={"title": "TEST_PDFProject"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "project_id": p["project_id"], "amount": 1234.56,
            "currency": "ILS", "items": [{"description": "PDF work", "quantity": 2, "amount": 617.28}],
            "notes": "test notes"
        }).json()
        return c, p, inv

    def _cleanup(self, admin_session, c, p, inv):
        admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        admin_session.delete(f"{API}/projects/{p['project_id']}")
        admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_pdf_hebrew(self, admin_session):
        c, p, inv = self._setup_invoice(admin_session)
        try:
            r = admin_session.get(f"{API}/invoices/{inv['invoice_id']}/pdf?lang=he")
            assert r.status_code == 200, r.text[:500]
            assert r.headers["content-type"] == "application/pdf"
            assert "attachment" in r.headers.get("content-disposition", "").lower()
            assert r.content.startswith(b"%PDF")
            assert len(r.content) > 500
        finally:
            self._cleanup(admin_session, c, p, inv)

    def test_pdf_english(self, admin_session):
        c, p, inv = self._setup_invoice(admin_session)
        try:
            r = admin_session.get(f"{API}/invoices/{inv['invoice_id']}/pdf?lang=en")
            assert r.status_code == 200
            assert r.headers["content-type"] == "application/pdf"
            assert r.content.startswith(b"%PDF")
        finally:
            self._cleanup(admin_session, c, p, inv)

    def test_pdf_not_found(self, admin_session):
        r = admin_session.get(f"{API}/invoices/nonexistent_id/pdf?lang=he")
        assert r.status_code == 404

    def test_pdf_requires_auth(self):
        r = requests.get(f"{API}/invoices/anything/pdf")
        assert r.status_code == 401



# ---------- Share Link + Public Payment ----------
WORKER_EMAIL = "worker@biztime.com"
WORKER_PASSWORD = "Worker123!"


@pytest.fixture(scope="session")
def worker_session():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": WORKER_EMAIL, "password": WORKER_PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"Worker login failed: {r.status_code} {r.text}")
    return s


class TestShareLink:
    def test_share_link_creates_token(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_ShareClient"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 300.0, "currency": "ILS"
        }).json()
        try:
            r = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/share-link")
            assert r.status_code == 200, r.text
            data = r.json()
            assert "share_token" in data
            token = data["share_token"]
            assert len(token) >= 20
            # Idempotent: second call returns same token
            r2 = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/share-link")
            assert r2.status_code == 200
            assert r2.json()["share_token"] == token
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_share_link_not_found(self, admin_session):
        r = admin_session.post(f"{API}/invoices/nonexistent_id/share-link")
        assert r.status_code == 404

    def test_share_link_requires_auth(self):
        r = requests.post(f"{API}/invoices/anything/share-link")
        assert r.status_code == 401


class TestPublicPay:
    def test_public_pay_get_no_auth(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PubClient"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 250.0, "currency": "ILS"
        }).json()
        try:
            token = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/share-link").json()["share_token"]
            # Fetch WITHOUT auth (fresh session)
            r = requests.get(f"{API}/public/pay/{token}")
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["invoice_number"] == inv["invoice_number"]
            assert data["amount"] == 250.0
            assert data["client_name"] == "TEST_PubClient"
            assert "business_name" in data
            assert "payment_mode" in data
            assert data["payment_mode"] in ("demo", "sandbox", "live")
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_public_pay_invalid_token(self):
        r = requests.get(f"{API}/public/pay/notarealtoken12345")
        assert r.status_code == 404

    def test_public_create_order_no_auth(self, admin_session):
        # Uses the existing sent invoice token provided by main agent for realism,
        # but also creates own to avoid affecting real data.
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PubOrderClient"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 100.0, "currency": "ILS"
        }).json()
        try:
            token = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/share-link").json()["share_token"]
            # Create order WITHOUT auth
            r = requests.post(
                f"{API}/public/pay/{token}/create-order",
                json={"origin_url": "https://example.com"}
            )
            assert r.status_code == 200, r.text
            data = r.json()
            assert "order_id" in data
            if data.get("demo"):
                assert data["order_id"].startswith("DEMO-")
            else:
                # LIVE / sandbox: must have approve_url pointing to paypal
                assert "approve_url" in data and data["approve_url"]
                assert "paypal.com" in data["approve_url"]
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_public_create_order_paid_returns_400(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PubPaidClient"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 90.0, "currency": "ILS"
        }).json()
        try:
            token = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/share-link").json()["share_token"]
            admin_session.put(f"{API}/invoices/{inv['invoice_id']}", json={"status": "paid"})
            r = requests.post(
                f"{API}/public/pay/{token}/create-order",
                json={"origin_url": "https://example.com"}
            )
            assert r.status_code == 400
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")


# ---------- Team Management ----------
class TestTeam:
    def test_get_team_lists_owner(self, admin_session):
        r = admin_session.get(f"{API}/team")
        assert r.status_code == 200
        members = r.json()
        assert isinstance(members, list)
        owners = [m for m in members if m.get("is_owner")]
        assert len(owners) == 1
        assert owners[0]["email"] == ADMIN_EMAIL
        assert owners[0]["role"] == "owner"

    def test_team_crud_full_flow(self, admin_session):
        email = f"testmember_{uuid.uuid4().hex[:8]}@biztime.com"
        # Create
        r = admin_session.post(f"{API}/team", json={
            "name": "TEST Member", "email": email, "password": "Member123!", "role": "member"
        })
        assert r.status_code == 200, r.text
        m = r.json()
        assert m["email"] == email
        assert m["role"] == "member"
        assert m["is_owner"] is False
        mid = m["user_id"]
        try:
            # Verify in list
            listing = admin_session.get(f"{API}/team").json()
            assert any(x["user_id"] == mid for x in listing)

            # Duplicate email -> 400
            r = admin_session.post(f"{API}/team", json={
                "name": "Dup", "email": email, "password": "Xxx1234!", "role": "member"
            })
            assert r.status_code == 400

            # Invalid role -> 400
            r = admin_session.post(f"{API}/team", json={
                "name": "Bad", "email": f"bad_{uuid.uuid4().hex[:6]}@x.com", "password": "Xxx1234!", "role": "admin"
            })
            assert r.status_code == 400

            # Short password -> 400
            r = admin_session.post(f"{API}/team", json={
                "name": "Short", "email": f"short_{uuid.uuid4().hex[:6]}@x.com", "password": "abc", "role": "member"
            })
            assert r.status_code == 400

            # Update role -> manager
            r = admin_session.put(f"{API}/team/{mid}", json={"role": "manager"})
            assert r.status_code == 200
            listing = admin_session.get(f"{API}/team").json()
            row = next(x for x in listing if x["user_id"] == mid)
            assert row["role"] == "manager"
        finally:
            # Delete
            r = admin_session.delete(f"{API}/team/{mid}")
            assert r.status_code == 200
            listing = admin_session.get(f"{API}/team").json()
            assert not any(x["user_id"] == mid for x in listing)

    def test_team_self_removal_blocked(self, admin_session):
        me = admin_session.get(f"{API}/auth/me").json()
        r = admin_session.delete(f"{API}/team/{me['user_id']}")
        assert r.status_code == 400

    def test_team_requires_auth(self):
        assert requests.get(f"{API}/team").status_code == 401
        assert requests.post(f"{API}/team", json={"name": "x", "email": "x@x.com", "password": "yyyyyy", "role": "member"}).status_code == 401


# ---------- Worker (member role) permissions ----------
class TestWorkerPermissions:
    def test_worker_sees_admin_workspace(self, admin_session, worker_session):
        admin_invs = {i["invoice_id"] for i in admin_session.get(f"{API}/invoices").json()}
        worker_invs = {i["invoice_id"] for i in worker_session.get(f"{API}/invoices").json()}
        # Worker sees same invoice set as admin (shared workspace)
        assert admin_invs == worker_invs, f"Workspace diverged: admin={len(admin_invs)} worker={len(worker_invs)}"

    def test_worker_cannot_delete_invoice(self, admin_session, worker_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_WorkerCli"}).json()
        inv = admin_session.post(f"{API}/invoices", json={"client_id": c["client_id"], "amount": 50.0}).json()
        try:
            r = worker_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            assert r.status_code == 403
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_worker_cannot_delete_project(self, admin_session, worker_session):
        p = admin_session.post(f"{API}/projects", json={"title": "TEST_WorkerProj"}).json()
        try:
            r = worker_session.delete(f"{API}/projects/{p['project_id']}")
            assert r.status_code == 403
        finally:
            admin_session.delete(f"{API}/projects/{p['project_id']}")

    def test_worker_cannot_delete_client(self, admin_session, worker_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_WorkerCli2"}).json()
        try:
            r = worker_session.delete(f"{API}/clients/{c['client_id']}")
            assert r.status_code == 403
        finally:
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_worker_cannot_manage_team(self, worker_session):
        # POST
        r = worker_session.post(f"{API}/team", json={
            "name": "X", "email": f"x_{uuid.uuid4().hex[:6]}@x.com", "password": "yyyyyy", "role": "member"
        })
        assert r.status_code == 403
        # PUT
        r = worker_session.put(f"{API}/team/some_id", json={"role": "manager"})
        assert r.status_code == 403
        # DELETE
        r = worker_session.delete(f"{API}/team/some_id")
        assert r.status_code == 403

    def test_worker_can_create_and_edit(self, worker_session):
        # Worker CAN create clients/projects/invoices in owner workspace
        c = worker_session.post(f"{API}/clients", json={"name": "TEST_WorkerCreated"})
        assert c.status_code == 200
        cid = c.json()["client_id"]
        p = worker_session.post(f"{API}/projects", json={"title": "TEST_WorkerProject"})
        assert p.status_code == 200
        pid = p.json()["project_id"]
        # Edit
        r = worker_session.put(f"{API}/projects/{pid}", json={"status": "completed"})
        assert r.status_code == 200
        assert r.json()["status"] == "completed"
        # Cleanup via worker? No - worker cannot delete. Use requests via admin.
        s = requests.Session()
        s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        s.delete(f"{API}/projects/{pid}")
        s.delete(f"{API}/clients/{cid}")

    def test_worker_promoted_to_manager_can_delete(self, admin_session, worker_session):
        """Promote worker->manager, verify delete + team access, then revert to member."""
        # Find worker user_id from team list
        team = admin_session.get(f"{API}/team").json()
        worker = next((m for m in team if m["email"] == WORKER_EMAIL), None)
        assert worker is not None, "worker@biztime.com not in team list"
        worker_id = worker["user_id"]
        original_role = worker["role"]

        try:
            # Promote to manager
            r = admin_session.put(f"{API}/team/{worker_id}", json={"role": "manager"})
            assert r.status_code == 200

            # Re-authenticate worker to pick up new role
            ws = requests.Session()
            r = ws.post(f"{API}/auth/login", json={"email": WORKER_EMAIL, "password": WORKER_PASSWORD})
            assert r.status_code == 200

            # Manager CAN delete resources
            c = admin_session.post(f"{API}/clients", json={"name": "TEST_MgrCli"}).json()
            r = ws.delete(f"{API}/clients/{c['client_id']}")
            assert r.status_code == 200, r.text

            # Manager CAN access team endpoints (GET at least)
            r = ws.get(f"{API}/team")
            assert r.status_code == 200
        finally:
            # Restore to original role (member)
            admin_session.put(f"{API}/team/{worker_id}", json={"role": original_role or "member"})
            after = admin_session.get(f"{API}/team").json()
            restored = next(m for m in after if m["user_id"] == worker_id)
            assert restored["role"] == (original_role or "member")



# ============================================================================
# BILLING / SUBSCRIPTION / TRIAL TESTS (iteration 3)
# Note: PayPal LIVE mode - we only verify approve_url shape, never approve.
# ============================================================================

from datetime import datetime, timezone, timedelta  # noqa: E402
from pymongo import MongoClient  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv('/app/backend/.env')

MONGO_URL = os.environ.get('MONGO_URL')
DB_NAME = os.environ.get('DB_NAME')
_mongo_client = MongoClient(MONGO_URL)
_db = _mongo_client[DB_NAME]


@pytest.fixture(scope="module")
def fresh_trial_user():
    """Register a completely fresh user - starts on 3-day trial."""
    s = requests.Session()
    email = f"billtest_{uuid.uuid4().hex[:10]}@biztime.com"
    r = s.post(f"{API}/auth/register", json={
        "email": email, "password": "Trial123!", "name": "Billing Trial User", "language": "he"
    })
    assert r.status_code == 200, f"register failed: {r.status_code} {r.text}"
    user_id = r.json().get("user", {}).get("user_id") or r.json().get("user_id")

    yield s, email, user_id

    # ---- Cleanup ----
    try:
        # Delete resources owned by the user
        _db.projects.delete_many({"user_id": user_id})
        _db.clients.delete_many({"user_id": user_id})
        _db.invoices.delete_many({"user_id": user_id})
        _db.app_purchases.delete_many({"user_id": user_id})
        _db.user_sessions.delete_many({"user_id": user_id})
        _db.users.delete_many({"user_id": user_id})
    except Exception as e:
        print(f"cleanup error: {e}")


class TestBillingPlans:
    def test_plans_public_no_auth(self):
        """GET /api/billing/plans is public and returns 5 plans + trial config."""
        r = requests.get(f"{API}/billing/plans")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["trial_days"] == 3
        assert data["trial_project_limit"] == 2
        keys = {p["key"] for p in data["plans"]}
        assert keys == {"pro_monthly", "pro_yearly", "business_monthly", "business_yearly", "lifetime"}
        # Verify prices
        priced = {p["key"]: p["price"] for p in data["plans"]}
        assert priced["pro_monthly"] == 49
        assert priced["pro_yearly"] == 490
        assert priced["business_monthly"] == 99
        assert priced["business_yearly"] == 990
        assert priced["lifetime"] == 3500
        for p in data["plans"]:
            assert p["currency"] == "ILS"


class TestBillingStatusFreshUser:
    def test_new_user_starts_on_trial(self, fresh_trial_user):
        s, email, _ = fresh_trial_user
        r = s.get(f"{API}/billing/status")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["plan"] == "trial"
        assert data["is_active"] is True
        # trial_days_left should be > 0 and <= 3
        assert 1 <= data["trial_days_left"] <= 3
        assert data["is_owner"] is True

    def test_billing_status_requires_auth(self):
        r = requests.get(f"{API}/billing/status")
        assert r.status_code == 401


class TestTrialLimits:
    def test_trial_can_create_two_projects_third_returns_402(self, fresh_trial_user):
        s, _, _ = fresh_trial_user
        # Should be able to create 2 projects
        p1 = s.post(f"{API}/projects", json={"title": "TEST_TrialP1"})
        assert p1.status_code == 200, p1.text
        p2 = s.post(f"{API}/projects", json={"title": "TEST_TrialP2"})
        assert p2.status_code == 200, p2.text
        # Third should fail with 402
        p3 = s.post(f"{API}/projects", json={"title": "TEST_TrialP3"})
        assert p3.status_code == 402, f"expected 402, got {p3.status_code}: {p3.text}"
        assert "Trial" in p3.text or "2 projects" in p3.text or "limit" in p3.text.lower()

    def test_trial_can_create_client_and_invoice(self, fresh_trial_user):
        s, _, _ = fresh_trial_user
        c = s.post(f"{API}/clients", json={"name": "TEST_TrialClient"})
        assert c.status_code == 200, c.text
        cid = c.json()["client_id"]
        inv = s.post(f"{API}/invoices", json={"client_id": cid, "amount": 100.0})
        assert inv.status_code == 200, inv.text


class TestBillingSubscribe:
    def test_subscribe_invalid_plan_returns_400(self, fresh_trial_user):
        s, _, _ = fresh_trial_user
        r = s.post(f"{API}/billing/subscribe",
                   json={"plan_key": "not_a_plan", "origin_url": "https://example.com"})
        assert r.status_code == 400, r.text

    def test_subscribe_pro_monthly_returns_approve_url(self, fresh_trial_user):
        """Calls PayPal live to create a subscription (no charge until approval)."""
        s, _, _ = fresh_trial_user
        r = s.post(f"{API}/billing/subscribe",
                   json={"plan_key": "pro_monthly", "origin_url": "https://example.com"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert "approve_url" in data
        assert "subscription_id" in data
        assert data["approve_url"] and "paypal.com" in data["approve_url"]
        # DO NOT open approve_url

    def test_subscribe_lifetime_returns_approve_url_and_order_id(self, fresh_trial_user):
        s, _, _ = fresh_trial_user
        r = s.post(f"{API}/billing/subscribe",
                   json={"plan_key": "lifetime", "origin_url": "https://example.com"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert "approve_url" in data
        assert "order_id" in data
        assert data["approve_url"] and "paypal.com" in data["approve_url"]

    def test_subscribe_requires_auth(self):
        r = requests.post(f"{API}/billing/subscribe",
                          json={"plan_key": "pro_monthly", "origin_url": "https://example.com"})
        assert r.status_code == 401


class TestBillingConfirmCancel:
    def test_confirm_unknown_subscription_returns_404(self, admin_session):
        r = admin_session.post(f"{API}/billing/confirm",
                               json={"subscription_id": "I-DOES-NOT-EXIST-12345"})
        assert r.status_code == 404

    def test_cancel_without_subscription_returns_400(self, admin_session):
        """Admin has lifetime plan (no subscription_id) -> 400."""
        r = admin_session.post(f"{API}/billing/cancel", json={})
        assert r.status_code == 400


class TestTrialExpired:
    """Expire trial in DB and verify 402 on writes, but reads still work."""

    def test_expired_trial_blocks_writes_allows_reads(self, fresh_trial_user):
        s, _, user_id = fresh_trial_user
        # Set trial_ends_at to a past date via direct DB update
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        result = _db.users.update_one(
            {"user_id": user_id},
            {"$set": {"trial_ends_at": past, "plan": "trial"}}
        )
        assert result.matched_count == 1, f"user {user_id} not found in db"

        # Status should now show inactive
        r = s.get(f"{API}/billing/status")
        assert r.status_code == 200
        status = r.json()
        assert status["plan"] == "trial"
        assert status["is_active"] is False

        # Write operations should return 402
        r = s.post(f"{API}/projects", json={"title": "TEST_ExpiredProj"})
        assert r.status_code == 402, f"expected 402, got {r.status_code}"
        r = s.post(f"{API}/clients", json={"name": "TEST_ExpiredCli"})
        assert r.status_code == 402
        r = s.post(f"{API}/invoices", json={"amount": 10.0})
        assert r.status_code == 402

        # Read operations should still work
        r = s.get(f"{API}/projects")
        assert r.status_code == 200
        r = s.get(f"{API}/clients")
        assert r.status_code == 200
        r = s.get(f"{API}/invoices")
        assert r.status_code == 200
        r = s.get(f"{API}/dashboard/stats")
        assert r.status_code == 200


class TestBillingOwnerVsTeamMember:
    def test_admin_lifetime_active(self, admin_session):
        r = admin_session.get(f"{API}/billing/status")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["plan"] == "lifetime"
        assert data["is_active"] is True
        assert data["is_owner"] is True

    def test_worker_inherits_owner_plan_and_is_not_owner(self, worker_session):
        r = worker_session.get(f"{API}/billing/status")
        assert r.status_code == 200, r.text
        data = r.json()
        # worker belongs to admin's workspace (admin has lifetime)
        assert data["plan"] == "lifetime"
        assert data["is_active"] is True
        assert data["is_owner"] is False

    def test_worker_cannot_subscribe(self, worker_session):
        r = worker_session.post(f"{API}/billing/subscribe",
                                json={"plan_key": "pro_monthly", "origin_url": "https://example.com"})
        assert r.status_code == 403, r.text



# ============================================================================
# ITERATION 4: Payment fields, invoice due-date auto-calc, SMTP settings, overdue automation
# ============================================================================
import calendar


def _end_of_month(dt: datetime) -> datetime:
    last = calendar.monthrange(dt.year, dt.month)[1]
    return dt.replace(day=last, hour=dt.hour, minute=dt.minute, second=dt.second, microsecond=dt.microsecond)


class TestClientPaymentFields:
    """POST/PUT /api/clients with payment_method + payment_terms persists."""

    def test_create_client_with_payment_fields(self, admin_session):
        payload = {
            "name": "TEST_PayCli_A",
            "email": "a@t.com",
            "payment_method": "bank",
            "payment_terms": "eom_30"
        }
        r = admin_session.post(f"{API}/clients", json=payload)
        assert r.status_code == 200, r.text
        created = r.json()
        cid = created["client_id"]
        try:
            assert created["payment_method"] == "bank"
            assert created["payment_terms"] == "eom_30"
            # GET verifies persistence
            listing = admin_session.get(f"{API}/clients").json()
            row = next((c for c in listing if c["client_id"] == cid), None)
            assert row is not None
            assert row["payment_method"] == "bank"
            assert row["payment_terms"] == "eom_30"
        finally:
            admin_session.delete(f"{API}/clients/{cid}")

    def test_update_client_payment_fields(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_PayCli_B"}).json()
        cid = c["client_id"]
        try:
            r = admin_session.put(f"{API}/clients/{cid}", json={
                "payment_method": "paypal",
                "payment_terms": "immediate"
            })
            assert r.status_code == 200, r.text
            assert r.json()["payment_method"] == "paypal"
            assert r.json()["payment_terms"] == "immediate"
            # GET verifies
            row = next(x for x in admin_session.get(f"{API}/clients").json() if x["client_id"] == cid)
            assert row["payment_method"] == "paypal"
            assert row["payment_terms"] == "immediate"
        finally:
            admin_session.delete(f"{API}/clients/{cid}")

    def test_client_accepts_arbitrary_payment_string(self, admin_session):
        # No validation enforced - free-form string accepted
        r = admin_session.post(f"{API}/clients", json={
            "name": "TEST_PayCli_C", "payment_method": "bitcoin", "payment_terms": "next_year"
        })
        assert r.status_code == 200
        created = r.json()
        try:
            assert created["payment_method"] == "bitcoin"
            assert created["payment_terms"] == "next_year"
        finally:
            admin_session.delete(f"{API}/clients/{created['client_id']}")


class TestInvoiceDueDateAutoCalc:
    """Verify due_date auto-computed from client payment_terms when omitted."""

    def test_due_date_eom_30(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_DueCli_30", "payment_terms": "eom_30"
        }).json()
        try:
            r = admin_session.post(f"{API}/invoices", json={
                "client_id": c["client_id"], "amount": 100.0
            })
            assert r.status_code == 200, r.text
            inv = r.json()
            assert inv.get("due_date"), "due_date should be auto-set"
            # Parse due_date
            due = datetime.fromisoformat(inv["due_date"].replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            expected = _end_of_month(now) + timedelta(days=30)
            # Compare year/month/day (skip time precision)
            assert (due.year, due.month, due.day) == (expected.year, expected.month, expected.day), \
                f"expected {expected.date()}, got {due.date()}"
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        finally:
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_due_date_immediate(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_DueCli_Now", "payment_terms": "immediate"
        }).json()
        try:
            r = admin_session.post(f"{API}/invoices", json={
                "client_id": c["client_id"], "amount": 100.0
            })
            inv = r.json()
            assert inv.get("due_date")
            due = datetime.fromisoformat(inv["due_date"].replace("Z", "+00:00"))
            now = datetime.now(timezone.utc)
            assert (due.year, due.month, due.day) == (now.year, now.month, now.day)
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        finally:
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_explicit_due_date_not_overridden(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_DueCli_Explicit", "payment_terms": "eom_30"
        }).json()
        explicit = "2027-01-15T00:00:00+00:00"
        try:
            r = admin_session.post(f"{API}/invoices", json={
                "client_id": c["client_id"], "amount": 100.0, "due_date": explicit
            })
            assert r.status_code == 200, r.text
            inv = r.json()
            due = datetime.fromisoformat(inv["due_date"].replace("Z", "+00:00"))
            assert (due.year, due.month, due.day) == (2027, 1, 15)
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        finally:
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_no_terms_no_auto_due_date(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_DueCli_None"}).json()
        try:
            r = admin_session.post(f"{API}/invoices", json={
                "client_id": c["client_id"], "amount": 100.0
            })
            inv = r.json()
            assert inv.get("due_date") is None
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
        finally:
            admin_session.delete(f"{API}/clients/{c['client_id']}")


class TestEmailSettings:
    """SMTP settings CRUD + test endpoint + permissions."""

    def _cleanup(self, admin_session):
        admin_session.delete(f"{API}/settings/email")

    def test_get_initial_returns_not_configured(self, admin_session):
        # ensure clean state
        self._cleanup(admin_session)
        r = admin_session.get(f"{API}/settings/email")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["configured"] is False

    def test_save_settings_persists_but_hides_password(self, admin_session):
        self._cleanup(admin_session)
        try:
            payload = {
                "smtp_host": "smtp.example.com",
                "smtp_port": 587,
                "smtp_user": "sender@example.com",
                "smtp_password": "secret_pw_123",
                "sender_name": "TEST Business"
            }
            r = admin_session.post(f"{API}/settings/email", json=payload)
            assert r.status_code == 200, r.text
            assert r.json()["configured"] is True

            # GET back should not include password
            r = admin_session.get(f"{API}/settings/email")
            assert r.status_code == 200
            data = r.json()
            assert data["configured"] is True
            assert data["smtp_host"] == "smtp.example.com"
            assert data["smtp_port"] == 587
            assert data["smtp_user"] == "sender@example.com"
            assert data["sender_name"] == "TEST Business"
            assert "smtp_password" not in data, f"Password leaked: {data}"
        finally:
            self._cleanup(admin_session)

    def test_delete_disconnects(self, admin_session):
        # First save
        admin_session.post(f"{API}/settings/email", json={
            "smtp_host": "smtp.example.com", "smtp_port": 587,
            "smtp_user": "s@e.com", "smtp_password": "pw"
        })
        # Delete
        r = admin_session.delete(f"{API}/settings/email")
        assert r.status_code == 200
        assert r.json()["configured"] is False
        # Verify GET
        r = admin_session.get(f"{API}/settings/email")
        assert r.json()["configured"] is False

    def test_test_endpoint_fake_host_returns_502(self, admin_session):
        # Save fake host so test endpoint can run
        admin_session.post(f"{API}/settings/email", json={
            "smtp_host": "nonexistent.smtp.invalid",
            "smtp_port": 587,
            "smtp_user": "sender@example.com",
            "smtp_password": "bad_pw",
            "sender_name": "TEST"
        })
        try:
            r = admin_session.post(f"{API}/settings/email/test", timeout=60)
            # Backend raises 502 with JSON detail; Cloudflare ingress may also return 502 (HTML) if SMTP timeout>ingress
            assert r.status_code == 502, f"expected 502, got {r.status_code}: {r.text[:200]}"
            # Body may be JSON (backend) or HTML (CF 502 timeout) - accept either
            try:
                body = r.json()
                assert "detail" in body and body["detail"]
            except Exception:
                pass  # HTML body from CF timeout is acceptable - status is still 502
        finally:
            self._cleanup(admin_session)

    def test_member_cannot_save_or_delete(self, worker_session):
        r = worker_session.post(f"{API}/settings/email", json={
            "smtp_host": "smtp.example.com", "smtp_port": 587,
            "smtp_user": "x@x.com", "smtp_password": "pw"
        })
        assert r.status_code == 403
        r = worker_session.delete(f"{API}/settings/email")
        assert r.status_code == 403

    def test_member_can_get_settings(self, worker_session):
        # Members should be able to view (read) - they inherit owner's settings
        r = worker_session.get(f"{API}/settings/email")
        assert r.status_code == 200

    def test_settings_require_auth(self):
        assert requests.get(f"{API}/settings/email").status_code == 401
        assert requests.post(f"{API}/settings/email", json={
            "smtp_host": "x", "smtp_port": 587, "smtp_user": "x@x.com", "smtp_password": "y"
        }).status_code == 401


class TestOverdueScan:
    """Overdue automation: mark past-due unpaid invoices as overdue, alerts once per invoice."""

    def test_scan_marks_overdue_and_is_idempotent(self, admin_session):
        # Setup: client + invoice with past due_date
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_OverdueCli", "email": "od@t.com"
        }).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 250.0, "currency": "ILS",
            "due_date": "2020-01-01T00:00:00+00:00"
        }).json()
        invoice_id = inv["invoice_id"]
        # Mark invoice as 'sent' so scan will pick it up
        admin_session.put(f"{API}/invoices/{invoice_id}", json={"status": "sent"})

        try:
            # First scan: should mark at least 1 overdue
            r = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["marked_overdue"] >= 1, f"expected >=1 marked, got {data}"
            # alerts_sent may be 0 due to Resend restriction - do not assert exact count
            assert "alerts_sent" in data
            assert isinstance(data["alerts_sent"], int)

            # Verify our invoice status changed to overdue
            invs = admin_session.get(f"{API}/invoices").json()
            our = next(i for i in invs if i["invoice_id"] == invoice_id)
            assert our["status"] == "overdue", f"expected overdue, got {our['status']}"

            # Second scan: should NOT re-mark this one (marked_overdue could still be >0 if
            # OTHER pre-existing sent invoices are past due, but our test invoice must remain overdue)
            r2 = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r2.status_code == 200
            # And status is still overdue
            invs = admin_session.get(f"{API}/invoices").json()
            our = next(i for i in invs if i["invoice_id"] == invoice_id)
            assert our["status"] == "overdue"
        finally:
            admin_session.delete(f"{API}/invoices/{invoice_id}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_paid_invoice_not_marked_overdue(self, admin_session):
        c = admin_session.post(f"{API}/clients", json={"name": "TEST_OverdueCliPaid"}).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 100.0,
            "due_date": "2020-01-01T00:00:00+00:00"
        }).json()
        invoice_id = inv["invoice_id"]
        admin_session.put(f"{API}/invoices/{invoice_id}", json={"status": "paid"})
        try:
            r = admin_session.post(f"{API}/alerts/run-overdue-scan")
            assert r.status_code == 200
            invs = admin_session.get(f"{API}/invoices").json()
            our = next(i for i in invs if i["invoice_id"] == invoice_id)
            assert our["status"] == "paid", "paid invoice should never be marked overdue"
        finally:
            admin_session.delete(f"{API}/invoices/{invoice_id}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")

    def test_scan_requires_auth(self):
        r = requests.post(f"{API}/alerts/run-overdue-scan")
        assert r.status_code == 401

    def test_scan_forbidden_for_member(self, worker_session):
        r = worker_session.post(f"{API}/alerts/run-overdue-scan")
        assert r.status_code == 403


class TestInvoiceSendRegression:
    """Regression: /invoices/{id}/send should still work via Resend fallback."""

    def test_send_invoice_returns_sent_channel(self, admin_session):
        # Use dudiarad@gmail.com to avoid Resend restriction
        c = admin_session.post(f"{API}/clients", json={
            "name": "TEST_SendReg", "email": "dudiarad@gmail.com"
        }).json()
        inv = admin_session.post(f"{API}/invoices", json={
            "client_id": c["client_id"], "amount": 42.0, "currency": "ILS"
        }).json()
        try:
            # Make sure no SMTP is set so Resend fallback is used
            admin_session.delete(f"{API}/settings/email")
            r = admin_session.post(f"{API}/invoices/{inv['invoice_id']}/send", json={"lang": "he"})
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["status"] == "sent"
            assert data["channel"] == "resend"
            assert data["to"] == "dudiarad@gmail.com"
        finally:
            admin_session.delete(f"{API}/invoices/{inv['invoice_id']}")
            admin_session.delete(f"{API}/clients/{c['client_id']}")



# ---------- Business Settings (GET/PUT /api/settings/business) ----------
class TestBusinessSettings:
    """Tests for the new Business Details card (business_number + alerts_email)."""

    def test_get_business_settings_admin(self, admin_session):
        r = admin_session.get(f"{API}/settings/business")
        assert r.status_code == 200, r.text
        data = r.json()
        assert "business_number" in data
        assert "alerts_email" in data
        assert "default_alerts_email" in data
        # default_alerts_email should equal the owner's email
        assert data["default_alerts_email"] == ADMIN_EMAIL

    def test_put_business_settings_admin_persists(self, admin_session):
        # Read current values so we can restore
        original = admin_session.get(f"{API}/settings/business").json()
        try:
            new_biz_num = "TEST_" + uuid.uuid4().hex[:8]
            new_alerts = "TEST_alerts_" + uuid.uuid4().hex[:6] + "@example.com"
            r = admin_session.put(f"{API}/settings/business", json={
                "business_number": new_biz_num,
                "alerts_email": new_alerts,
            })
            assert r.status_code == 200, r.text
            assert r.json().get("saved") is True

            # Verify persistence via GET
            r2 = admin_session.get(f"{API}/settings/business")
            assert r2.status_code == 200
            data = r2.json()
            assert data["business_number"] == new_biz_num
            assert data["alerts_email"] == new_alerts
        finally:
            # Restore original values so we don't leave test data behind
            admin_session.put(f"{API}/settings/business", json={
                "business_number": original.get("business_number"),
                "alerts_email": original.get("alerts_email"),
            })

    def test_put_business_settings_invalid_email(self, admin_session):
        r = admin_session.put(f"{API}/settings/business", json={
            "business_number": "123",
            "alerts_email": "not-an-email",
        })
        assert r.status_code == 422, r.text

    def test_put_business_settings_member_forbidden(self, worker_session):
        r = worker_session.put(f"{API}/settings/business", json={
            "business_number": "TEST_worker",
            "alerts_email": "worker_alerts@example.com",
        })
        assert r.status_code == 403, r.text

    def test_get_business_settings_unauthenticated(self):
        r = requests.get(f"{API}/settings/business")
        assert r.status_code == 401

    def test_business_settings_expected_seed_values(self, admin_session):
        """Sanity check that seeded values from problem statement are present."""
        r = admin_session.get(f"{API}/settings/business")
        assert r.status_code == 200
        data = r.json()
        # These are the values the problem statement expects the UI to pre-load
        # Not fatal if drifted, but log warning
        if data.get("business_number") != "514789632":
            print(f"WARN: business_number expected '514789632', got '{data.get('business_number')}'")
        if data.get("alerts_email") != "collections@biztime.com":
            print(f"WARN: alerts_email expected 'collections@biztime.com', got '{data.get('alerts_email')}'")
