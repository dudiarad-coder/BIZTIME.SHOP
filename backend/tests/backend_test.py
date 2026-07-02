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
