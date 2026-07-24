from fastapi import FastAPI, APIRouter, HTTPException, Response, Request
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import bcrypt
import httpx
import asyncio
import base64
import math
import calendar
import aiosmtplib
from cryptography.fernet import Fernet
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from weasyprint import HTML as WeasyHTML
from starlette.concurrency import run_in_threadpool


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# ============= MODELS =============

class UserBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: EmailStr
    name: str
    picture: Optional[str] = None
    role: str = "user"
    owner_id: Optional[str] = None
    language: str = "he"
    created_at: datetime

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str
    language: str = "he"

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class SessionResponse(BaseModel):
    session_token: str
    user: UserBase

class ProjectBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    project_id: str
    user_id: str
    title: str
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    status: str = "active"  # active, completed, on_hold
    budget: float = 0.0
    spent: float = 0.0
    deadline: Optional[datetime] = None
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class ProjectCreate(BaseModel):
    title: str
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    status: str = "active"
    budget: float = 0.0
    deadline: Optional[datetime] = None
    description: Optional[str] = None

class ProjectUpdate(BaseModel):
    title: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    status: Optional[str] = None
    budget: Optional[float] = None
    spent: Optional[float] = None
    deadline: Optional[datetime] = None
    description: Optional[str] = None

class ClientBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    client_id: str
    user_id: str
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None
    payment_method: Optional[str] = None
    payment_terms: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class ClientCreate(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None
    payment_method: Optional[str] = None
    payment_terms: Optional[str] = None

class ClientUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None
    payment_method: Optional[str] = None
    payment_terms: Optional[str] = None

class InvoiceBase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    invoice_id: str
    user_id: str
    project_id: Optional[str] = None
    client_id: Optional[str] = None
    invoice_number: str
    amount: float
    currency: str = "ILS"
    status: str = "draft"  # draft, sent, paid, overdue
    issue_date: datetime
    due_date: Optional[datetime] = None
    items: List[dict] = []
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

class InvoiceCreate(BaseModel):
    project_id: Optional[str] = None
    client_id: Optional[str] = None
    amount: float
    currency: str = "ILS"
    due_date: Optional[datetime] = None
    items: List[dict] = []
    notes: Optional[str] = None

class InvoiceUpdate(BaseModel):
    status: Optional[str] = None
    amount: Optional[float] = None
    due_date: Optional[datetime] = None
    items: Optional[List[dict]] = None
    notes: Optional[str] = None

class DashboardStats(BaseModel):
    total_projects: int
    active_projects: int
    completed_projects: int
    total_clients: int
    total_revenue: float
    pending_revenue: float
    total_invoices: int
    paid_invoices: int


# ============= AUTH HELPERS =============

def hash_password(password: str) -> str:
    """Hash password using bcrypt"""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash"""
    return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))

async def get_current_user(request: Request) -> dict:
    """Get current user from session token (cookie or header)"""
    # Check cookie first (httpOnly)
    session_token = request.cookies.get("session_token")
    
    # Fallback to Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            session_token = auth_header.replace("Bearer ", "")
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Find session in database
    session_doc = await db.user_sessions.find_one(
        {"session_token": session_token},
        {"_id": 0}
    )
    
    if not session_doc:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    # Check expiration
    expires_at = session_doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")
    
    # Get user
    user_doc = await db.users.find_one(
        {"user_id": session_doc["user_id"]},
        {"_id": 0}
    )
    
    if not user_doc:
        raise HTTPException(status_code=401, detail="User not found")
    
    return user_doc


def workspace_of(user: dict) -> str:
    return user.get("owner_id") or user["user_id"]


def is_team_member(user: dict) -> bool:
    return bool(user.get("owner_id"))


def can_delete(user: dict) -> bool:
    return not is_team_member(user) or user.get("role") == "manager"


def can_manage_team(user: dict) -> bool:
    return not is_team_member(user) or user.get("role") == "manager"


# ============= BILLING HELPERS =============

PLAN_DEFS = {
    "pro_monthly": {"name": "BizTime Pro (Monthly)", "price": "49.00", "interval": "MONTH", "tier": "pro"},
    "pro_yearly": {"name": "BizTime Pro (Yearly)", "price": "490.00", "interval": "YEAR", "tier": "pro"},
    "business_monthly": {"name": "BizTime Business (Monthly)", "price": "99.00", "interval": "MONTH", "tier": "business"},
    "business_yearly": {"name": "BizTime Business (Yearly)", "price": "990.00", "interval": "YEAR", "tier": "business"},
}
LIFETIME_PRICE = "3500.00"
TRIAL_PROJECT_LIMIT = 2


async def get_workspace_owner(user: dict) -> dict:
    ws = workspace_of(user)
    if ws == user["user_id"]:
        return user
    owner = await db.users.find_one({"user_id": ws}, {"_id": 0})
    return owner or user


def compute_billing(owner: dict) -> dict:
    plan = owner.get("plan", "trial")
    now = datetime.now(timezone.utc)
    if plan in ("pro", "business", "lifetime"):
        return {"plan": plan, "is_active": True, "trial_ends_at": None, "trial_days_left": 0,
                "subscription_id": owner.get("paypal_subscription_id")}
    trial_end = owner.get("trial_ends_at")
    if isinstance(trial_end, str):
        trial_end = datetime.fromisoformat(trial_end)
    if trial_end and trial_end.tzinfo is None:
        trial_end = trial_end.replace(tzinfo=timezone.utc)
    if not trial_end:
        # Legacy users without trial data get a fresh 3-day trial from now
        trial_end = now + timedelta(days=3)
    active = now < trial_end
    days_left = max(0, math.ceil((trial_end - now).total_seconds() / 86400)) if active else 0
    return {"plan": "trial", "is_active": active, "trial_ends_at": trial_end.isoformat(),
            "trial_days_left": days_left, "subscription_id": None}


async def get_billing_for(user: dict) -> dict:
    owner = await get_workspace_owner(user)
    billing = compute_billing(owner)
    if not owner.get("trial_ends_at") and billing["plan"] == "trial":
        await db.users.update_one(
            {"user_id": owner["user_id"]},
            {"$set": {"plan": "trial", "trial_ends_at": billing["trial_ends_at"]}}
        )
    return billing


async def require_active_plan(user: dict) -> dict:
    billing = await get_billing_for(user)
    if not billing["is_active"]:
        raise HTTPException(status_code=402, detail="Subscription required")
    return billing


def compute_due_date(terms: str, base: datetime) -> Optional[datetime]:
    if not terms:
        return None
    last_day = calendar.monthrange(base.year, base.month)[1]
    eom = base.replace(day=last_day)
    mapping = {
        "immediate": base,
        "eom": eom,
        "eom_30": eom + timedelta(days=30),
        "eom_60": eom + timedelta(days=60),
        "eom_90": eom + timedelta(days=90)
    }
    return mapping.get(terms)


# ============= AUTH ROUTES =============

@api_router.post("/auth/register", response_model=SessionResponse)
async def register(user_data: UserCreate, response: Response):
    """Register new user with email/password"""
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    hashed_password = hash_password(user_data.password)
    
    user_doc = {
        "user_id": user_id,
        "email": user_data.email,
        "password": hashed_password,
        "name": user_data.name,
        "picture": None,
        "role": "user",
        "language": user_data.language,
        "plan": "trial",
        "trial_ends_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.users.insert_one(user_doc)
    
    # Create session
    session_token = f"session_{uuid.uuid4().hex}"
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session_doc = {
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": expires_at,
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.user_sessions.insert_one(session_doc)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    
    # Return user without password
    user_doc.pop("password", None)
    user_doc.pop("_id", None)
    
    return SessionResponse(
        session_token=session_token,
        user=UserBase(**user_doc)
    )

@api_router.post("/auth/login", response_model=SessionResponse)
async def login(credentials: UserLogin, response: Response):
    """Login with email/password"""
    # Find user
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Verify password
    if not user_doc.get("password"):
        raise HTTPException(status_code=401, detail="Please use Google login")
    
    if not verify_password(credentials.password, user_doc["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Create session
    session_token = f"session_{uuid.uuid4().hex}"
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session_doc = {
        "user_id": user_doc["user_id"],
        "session_token": session_token,
        "expires_at": expires_at,
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.user_sessions.insert_one(session_doc)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    
    # Return user without password
    user_doc.pop("password", None)
    
    return SessionResponse(
        session_token=session_token,
        user=UserBase(**user_doc)
    )

@api_router.post("/auth/google-session")
async def google_session(request: Request, response: Response):
    """Exchange Google session_id for user session"""
    body = await request.json()
    session_id = body.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
    # Call Emergent Auth API
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
            headers={"X-Session-ID": session_id}
        )
        
        if resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Invalid session_id")
        
        google_data = resp.json()
    
    # Find or create user
    user_doc = await db.users.find_one({"email": google_data["email"]}, {"_id": 0})
    
    if not user_doc:
        # Create new user
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        user_doc = {
            "user_id": user_id,
            "email": google_data["email"],
            "name": google_data["name"],
            "picture": google_data.get("picture"),
            "role": "user",
            "language": "he",
            "plan": "trial",
            "trial_ends_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
            "created_at": datetime.now(timezone.utc)
        }
        await db.users.insert_one(user_doc)
    else:
        # Update existing user data
        await db.users.update_one(
            {"user_id": user_doc["user_id"]},
            {"$set": {
                "name": google_data["name"],
                "picture": google_data.get("picture")
            }}
        )
    
    # Create session
    session_token = google_data["session_token"]
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)
    
    session_doc = {
        "user_id": user_doc["user_id"],
        "session_token": session_token,
        "expires_at": expires_at,
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.user_sessions.insert_one(session_doc)
    
    # Set cookie
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7 * 24 * 60 * 60
    )
    
    # Return user
    user_doc.pop("password", None)
    user_doc.pop("_id", None)
    
    return SessionResponse(
        session_token=session_token,
        user=UserBase(**user_doc)
    )

@api_router.get("/auth/me", response_model=UserBase)
async def get_me(request: Request):
    """Get current user info"""
    user_doc = await get_current_user(request)
    user_doc.pop("password", None)
    return UserBase(**user_doc)

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    """Logout user"""
    session_token = request.cookies.get("session_token")
    
    if session_token:
        # Delete session from database
        await db.user_sessions.delete_one({"session_token": session_token})
    
    # Clear cookie
    response.delete_cookie(key="session_token", path="/")
    
    return {"message": "Logged out successfully"}


# ============= PROJECT ROUTES =============

@api_router.get("/projects", response_model=List[ProjectBase])
async def get_projects(request: Request):
    """Get all projects for current user"""
    user = await get_current_user(request)
    
    projects = await db.projects.find(
        {"user_id": workspace_of(user)},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return projects

@api_router.post("/projects", response_model=ProjectBase)
async def create_project(project_data: ProjectCreate, request: Request):
    """Create new project"""
    user = await get_current_user(request)
    billing = await require_active_plan(user)
    if billing["plan"] == "trial":
        count = await db.projects.count_documents({"user_id": workspace_of(user)})
        if count >= TRIAL_PROJECT_LIMIT:
            raise HTTPException(status_code=402, detail="Trial limited to 2 projects")
    
    project_id = f"proj_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    project_doc = {
        "project_id": project_id,
        "user_id": workspace_of(user),
        **project_data.model_dump(),
        "spent": 0.0,
        "created_at": now,
        "updated_at": now
    }
    
    # Convert deadline to ISO string if exists
    if project_doc.get("deadline"):
        project_doc["deadline"] = project_doc["deadline"].isoformat()
    
    await db.projects.insert_one(project_doc)
    
    # Convert back for response
    if project_doc.get("deadline"):
        project_doc["deadline"] = datetime.fromisoformat(project_doc["deadline"])
    
    return ProjectBase(**project_doc)

@api_router.put("/projects/{project_id}", response_model=ProjectBase)
async def update_project(project_id: str, project_data: ProjectUpdate, request: Request):
    """Update project"""
    user = await get_current_user(request)
    
    # Check if project exists and belongs to user
    existing_project = await db.projects.find_one(
        {"project_id": project_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    
    if not existing_project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Update fields
    update_data = {k: v for k, v in project_data.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc)
    
    # Convert deadline to ISO string if exists
    if update_data.get("deadline"):
        update_data["deadline"] = update_data["deadline"].isoformat()
    
    await db.projects.update_one(
        {"project_id": project_id},
        {"$set": update_data}
    )
    
    # Get updated project
    updated_project = await db.projects.find_one(
        {"project_id": project_id},
        {"_id": 0}
    )
    
    # Convert deadline back
    if updated_project.get("deadline") and isinstance(updated_project["deadline"], str):
        updated_project["deadline"] = datetime.fromisoformat(updated_project["deadline"])
    
    return ProjectBase(**updated_project)

@api_router.delete("/projects/{project_id}")
async def delete_project(project_id: str, request: Request):
    """Delete project"""
    user = await get_current_user(request)
    if not can_delete(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    result = await db.projects.delete_one(
        {"project_id": project_id, "user_id": workspace_of(user)}
    )
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {"message": "Project deleted successfully"}


# ============= CLIENT ROUTES =============

@api_router.get("/clients", response_model=List[ClientBase])
async def get_clients(request: Request):
    """Get all clients for current user"""
    user = await get_current_user(request)
    
    clients = await db.clients.find(
        {"user_id": workspace_of(user)},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return clients

@api_router.post("/clients", response_model=ClientBase)
async def create_client(client_data: ClientCreate, request: Request):
    """Create new client"""
    user = await get_current_user(request)
    await require_active_plan(user)
    
    client_id = f"client_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    client_doc = {
        "client_id": client_id,
        "user_id": workspace_of(user),
        **client_data.model_dump(),
        "created_at": now,
        "updated_at": now
    }
    
    await db.clients.insert_one(client_doc)
    
    return ClientBase(**client_doc)

@api_router.put("/clients/{client_id}", response_model=ClientBase)
async def update_client(client_id: str, client_data: ClientUpdate, request: Request):
    """Update client"""
    user = await get_current_user(request)
    
    # Check if client exists and belongs to user
    existing_client = await db.clients.find_one(
        {"client_id": client_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    
    if not existing_client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    # Update fields
    update_data = {k: v for k, v in client_data.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc)
    
    await db.clients.update_one(
        {"client_id": client_id},
        {"$set": update_data}
    )
    
    # Get updated client
    updated_client = await db.clients.find_one(
        {"client_id": client_id},
        {"_id": 0}
    )
    
    return ClientBase(**updated_client)

@api_router.delete("/clients/{client_id}")
async def delete_client(client_id: str, request: Request):
    """Delete client"""
    user = await get_current_user(request)
    if not can_delete(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    result = await db.clients.delete_one(
        {"client_id": client_id, "user_id": workspace_of(user)}
    )
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Client not found")
    
    return {"message": "Client deleted successfully"}


# ============= INVOICE ROUTES =============

@api_router.get("/invoices", response_model=List[InvoiceBase])
async def get_invoices(request: Request):
    """Get all invoices for current user"""
    user = await get_current_user(request)
    
    invoices = await db.invoices.find(
        {"user_id": workspace_of(user)},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return invoices

@api_router.post("/invoices", response_model=InvoiceBase)
async def create_invoice(invoice_data: InvoiceCreate, request: Request):
    """Create new invoice"""
    user = await get_current_user(request)
    await require_active_plan(user)
    
    invoice_id = f"inv_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    # Auto-calculate due date from client's payment terms
    if not invoice_data.due_date and invoice_data.client_id:
        terms_client = await db.clients.find_one(
            {"client_id": invoice_data.client_id}, {"_id": 0, "payment_terms": 1})
        if terms_client and terms_client.get("payment_terms"):
            invoice_data.due_date = compute_due_date(terms_client["payment_terms"], now)
    
    # Generate invoice number
    invoice_count = await db.invoices.count_documents({"user_id": workspace_of(user)})
    invoice_number = f"INV-{invoice_count + 1:05d}"
    
    invoice_doc = {
        "invoice_id": invoice_id,
        "user_id": workspace_of(user),
        "invoice_number": invoice_number,
        **invoice_data.model_dump(),
        "status": "draft",
        "issue_date": now,
        "created_at": now,
        "updated_at": now
    }
    
    # Convert dates to ISO strings
    if invoice_doc.get("due_date"):
        invoice_doc["due_date"] = invoice_doc["due_date"].isoformat()
    invoice_doc["issue_date"] = invoice_doc["issue_date"].isoformat()
    
    await db.invoices.insert_one(invoice_doc)
    
    # Convert back for response
    invoice_doc["issue_date"] = datetime.fromisoformat(invoice_doc["issue_date"])
    if invoice_doc.get("due_date"):
        invoice_doc["due_date"] = datetime.fromisoformat(invoice_doc["due_date"])
    
    return InvoiceBase(**invoice_doc)

@api_router.put("/invoices/{invoice_id}", response_model=InvoiceBase)
async def update_invoice(invoice_id: str, invoice_data: InvoiceUpdate, request: Request):
    """Update invoice"""
    user = await get_current_user(request)
    
    # Check if invoice exists and belongs to user
    existing_invoice = await db.invoices.find_one(
        {"invoice_id": invoice_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    
    if not existing_invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    # Update fields
    update_data = {k: v for k, v in invoice_data.model_dump().items() if v is not None}
    update_data["updated_at"] = datetime.now(timezone.utc)
    
    # Convert dates
    if update_data.get("due_date"):
        update_data["due_date"] = update_data["due_date"].isoformat()
    
    await db.invoices.update_one(
        {"invoice_id": invoice_id},
        {"$set": update_data}
    )
    
    # Get updated invoice
    updated_invoice = await db.invoices.find_one(
        {"invoice_id": invoice_id},
        {"_id": 0}
    )
    
    # Convert dates back
    if updated_invoice.get("issue_date") and isinstance(updated_invoice["issue_date"], str):
        updated_invoice["issue_date"] = datetime.fromisoformat(updated_invoice["issue_date"])
    if updated_invoice.get("due_date") and isinstance(updated_invoice["due_date"], str):
        updated_invoice["due_date"] = datetime.fromisoformat(updated_invoice["due_date"])
    
    return InvoiceBase(**updated_invoice)

@api_router.delete("/invoices/{invoice_id}")
async def delete_invoice(invoice_id: str, request: Request):
    """Delete invoice"""
    user = await get_current_user(request)
    if not can_delete(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    
    result = await db.invoices.delete_one(
        {"invoice_id": invoice_id, "user_id": workspace_of(user)}
    )
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    return {"message": "Invoice deleted successfully"}


# ============= DASHBOARD ROUTES =============

@api_router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(request: Request):
    """Get dashboard statistics"""
    user = await get_current_user(request)
    user_id = workspace_of(user)
    
    # Count projects
    total_projects = await db.projects.count_documents({"user_id": user_id})
    active_projects = await db.projects.count_documents({"user_id": user_id, "status": "active"})
    completed_projects = await db.projects.count_documents({"user_id": user_id, "status": "completed"})
    
    # Count clients
    total_clients = await db.clients.count_documents({"user_id": user_id})
    
    # Calculate revenue
    invoices = await db.invoices.find({"user_id": user_id}, {"_id": 0, "amount": 1, "status": 1}).to_list(1000)
    total_revenue = sum(inv["amount"] for inv in invoices if inv["status"] == "paid")
    pending_revenue = sum(inv["amount"] for inv in invoices if inv["status"] in ["draft", "sent"])
    
    total_invoices = len(invoices)
    paid_invoices = sum(1 for inv in invoices if inv["status"] == "paid")
    
    return DashboardStats(
        total_projects=total_projects,
        active_projects=active_projects,
        completed_projects=completed_projects,
        total_clients=total_clients,
        total_revenue=total_revenue,
        pending_revenue=pending_revenue,
        total_invoices=total_invoices,
        paid_invoices=paid_invoices
    )


# ============= PAYPAL PAYMENTS =============

PAYPAL_CLIENT_ID = os.environ.get("PAYPAL_CLIENT_ID", "")
PAYPAL_CLIENT_SECRET = os.environ.get("PAYPAL_CLIENT_SECRET", "")
PAYPAL_MODE = os.environ.get("PAYPAL_MODE", "sandbox")
PAYPAL_BASE = "https://api-m.paypal.com" if PAYPAL_MODE == "live" else "https://api-m.sandbox.paypal.com"


def paypal_configured() -> bool:
    return bool(PAYPAL_CLIENT_ID and PAYPAL_CLIENT_SECRET)


async def get_paypal_token() -> str:
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/oauth2/token",
            auth=(PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET),
            data={"grant_type": "client_credentials"}
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail="PayPal authentication failed")
        return resp.json()["access_token"]


class CreateOrderRequest(BaseModel):
    invoice_id: str
    origin_url: str


class CaptureOrderRequest(BaseModel):
    order_id: str


@api_router.get("/payments/config")
async def get_payments_config(request: Request):
    await get_current_user(request)
    mode = PAYPAL_MODE if paypal_configured() else "demo"
    return {"mode": mode, "provider": "paypal"}


@api_router.post("/payments/paypal/create-order")
async def create_paypal_order(order_req: CreateOrderRequest, request: Request):
    user = await get_current_user(request)

    invoice = await db.invoices.find_one(
        {"invoice_id": order_req.invoice_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if invoice["status"] == "paid":
        raise HTTPException(status_code=400, detail="Invoice already paid")

    amount = float(invoice["amount"])
    currency = invoice.get("currency", "ILS")
    now = datetime.now(timezone.utc)

    if not paypal_configured():
        # Demo mode - simulated payment flow
        order_id = f"DEMO-{uuid.uuid4().hex[:16].upper()}"
        await db.payment_transactions.insert_one({
            "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
            "user_id": workspace_of(user),
            "invoice_id": invoice["invoice_id"],
            "provider": "paypal",
            "mode": "demo",
            "paypal_order_id": order_id,
            "amount": amount,
            "currency": currency,
            "status": "created",
            "created_at": now.isoformat(),
            "updated_at": now.isoformat()
        })
        return {"demo": True, "order_id": order_id, "amount": amount, "currency": currency}

    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v2/checkout/orders",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "intent": "CAPTURE",
                "purchase_units": [{
                    "reference_id": invoice["invoice_id"],
                    "description": f"Invoice {invoice['invoice_number']}",
                    "amount": {"currency_code": currency, "value": f"{amount:.2f}"}
                }],
                "application_context": {
                    "brand_name": "BizTime",
                    "user_action": "PAY_NOW",
                    "return_url": f"{order_req.origin_url}/payments/return",
                    "cancel_url": f"{order_req.origin_url}/invoices"
                }
            }
        )
    if resp.status_code not in (200, 201):
        logging.getLogger(__name__).error(f"PayPal order creation failed: {resp.text}")
        raise HTTPException(status_code=502, detail="PayPal order creation failed")

    order = resp.json()
    approve_url = next(
        (link["href"] for link in order.get("links", []) if link.get("rel") in ("approve", "payer-action")),
        None
    )
    await db.payment_transactions.insert_one({
        "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
        "user_id": workspace_of(user),
        "invoice_id": invoice["invoice_id"],
        "provider": "paypal",
        "mode": PAYPAL_MODE,
        "paypal_order_id": order["id"],
        "amount": amount,
        "currency": currency,
        "status": "created",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat()
    })
    return {"demo": False, "order_id": order["id"], "approve_url": approve_url}


@api_router.post("/payments/paypal/capture-order")
async def capture_paypal_order(capture_req: CaptureOrderRequest, request: Request):
    user = await get_current_user(request)

    txn = await db.payment_transactions.find_one(
        {"paypal_order_id": capture_req.order_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    if not txn:
        raise HTTPException(status_code=404, detail="Payment not found")

    if txn["status"] == "completed":
        return {"status": "COMPLETED", "invoice_id": txn["invoice_id"], "already_captured": True}

    now = datetime.now(timezone.utc)

    if txn["mode"] == "demo":
        capture_status = "COMPLETED"
    else:
        token = await get_paypal_token()
        async with httpx.AsyncClient() as http:
            resp = await http.post(
                f"{PAYPAL_BASE}/v2/checkout/orders/{capture_req.order_id}/capture",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            )
        if resp.status_code not in (200, 201):
            logging.getLogger(__name__).error(f"PayPal capture failed: {resp.text}")
            raise HTTPException(status_code=502, detail="PayPal capture failed")
        capture_status = resp.json().get("status", "FAILED")

    if capture_status == "COMPLETED":
        await db.payment_transactions.update_one(
            {"paypal_order_id": capture_req.order_id},
            {"$set": {"status": "completed", "updated_at": now.isoformat()}}
        )
        await db.invoices.update_one(
            {"invoice_id": txn["invoice_id"]},
            {"$set": {"status": "paid", "updated_at": now}}
        )
    return {"status": capture_status, "invoice_id": txn["invoice_id"]}


@api_router.get("/payments/transactions")
async def get_payment_transactions(request: Request):
    user = await get_current_user(request)
    return await db.payment_transactions.find(
        {"user_id": workspace_of(user)}, {"_id": 0}
    ).sort("created_at", -1).to_list(1000)


# ============= INVOICE PDF =============

PDF_LABELS = {
    "he": {
        "invoice": "חשבונית", "number": "מספר", "issue_date": "תאריך הנפקה",
        "due_date": "תאריך לתשלום", "bill_to": "לכבוד", "from": "מאת",
        "business_number": "מס' עוסק",
        "project": "פרויקט", "total": "סה\"כ לתשלום", "status": "סטטוס",
        "notes": "הערות", "phone": "טלפון", "email": "אימייל",
        "description": "תיאור", "quantity": "כמות", "price": "מחיר",
        "statuses": {"draft": "טיוטה", "sent": "נשלחה", "paid": "שולמה", "overdue": "באיחור"},
        "footer": "הופק באמצעות BizTime - ניהול משאבים וזמן לעסקים"
    },
    "en": {
        "invoice": "Invoice", "number": "Number", "issue_date": "Issue Date",
        "due_date": "Due Date", "bill_to": "Bill To", "from": "From",
        "business_number": "Business ID",
        "project": "Project", "total": "Total Due", "status": "Status",
        "notes": "Notes", "phone": "Phone", "email": "Email",
        "description": "Description", "quantity": "Qty", "price": "Price",
        "statuses": {"draft": "Draft", "sent": "Sent", "paid": "Paid", "overdue": "Overdue"},
        "footer": "Generated by BizTime - Resource & Time Management"
    }
}

CURRENCY_SYMBOLS = {"ILS": "₪", "USD": "$", "EUR": "€"}


def format_pdf_date(value):
    if not value:
        return "-"
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.strftime("%d/%m/%Y")


def build_invoice_html(invoice, client, project, user, lang):
    labels = PDF_LABELS.get(lang, PDF_LABELS["he"])
    is_rtl = lang == "he"
    direction = "rtl" if is_rtl else "ltr"
    symbol = CURRENCY_SYMBOLS.get(invoice.get("currency", "ILS"), invoice.get("currency", ""))
    status_label = labels["statuses"].get(invoice["status"], invoice["status"])
    status_colors = {"paid": "#16a34a", "sent": "#2563eb", "overdue": "#dc2626", "draft": "#6b7280"}
    status_color = status_colors.get(invoice["status"], "#6b7280")

    client_html = ""
    if client:
        parts = [f"<strong>{client['name']}</strong>"]
        if client.get("company"):
            parts.append(client["company"])
        if client.get("email"):
            parts.append(f"{labels['email']}: {client['email']}")
        if client.get("phone"):
            parts.append(f"{labels['phone']}: {client['phone']}")
        if client.get("address"):
            parts.append(client["address"])
        client_html = "<br/>".join(parts)

    items_html = ""
    items = invoice.get("items") or []
    if items:
        rows = ""
        for item in items:
            desc = item.get("description") or item.get("name") or "-"
            qty = item.get("quantity", 1)
            price = item.get("price") or item.get("amount") or 0
            rows += f"<tr><td>{desc}</td><td>{qty}</td><td>{symbol}{float(price):,.2f}</td></tr>"
        items_html = f"""
        <table class="items">
            <thead><tr><th>{labels['description']}</th><th>{labels['quantity']}</th><th>{labels['price']}</th></tr></thead>
            <tbody>{rows}</tbody>
        </table>"""

    project_html = f"<p><strong>{labels['project']}:</strong> {project['title']}</p>" if project else ""
    notes_html = f"""<div class="notes"><strong>{labels['notes']}:</strong><br/>{invoice['notes']}</div>""" if invoice.get("notes") else ""

    return f"""<!DOCTYPE html>
<html dir="{direction}" lang="{lang}">
<head><meta charset="utf-8"/>
<style>
    @page {{ size: A4; margin: 2cm; }}
    body {{ font-family: 'FreeSans', sans-serif; color: #1f2937; font-size: 13px; direction: {direction}; }}
    .header {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 3px solid #7c3aed; padding-bottom: 16px; margin-bottom: 24px; }}
    .brand {{ font-size: 28px; font-weight: bold; color: #7c3aed; }}
    .invoice-title {{ font-size: 22px; font-weight: bold; }}
    .invoice-number {{ color: #6b7280; margin-top: 4px; }}
    .meta {{ display: flex; justify-content: space-between; margin-bottom: 24px; }}
    .meta .box {{ width: 48%; }}
    .box h3 {{ font-size: 12px; text-transform: uppercase; color: #9ca3af; margin-bottom: 6px; }}
    .dates {{ margin-bottom: 24px; }}
    .dates p {{ margin: 2px 0; }}
    .status {{ display: inline-block; padding: 4px 14px; border-radius: 999px; color: white; background: {status_color}; font-size: 12px; font-weight: bold; }}
    table.items {{ width: 100%; border-collapse: collapse; margin: 16px 0; }}
    table.items th {{ background: #f3f4f6; padding: 8px; text-align: {"right" if is_rtl else "left"}; font-size: 12px; }}
    table.items td {{ padding: 8px; border-bottom: 1px solid #e5e7eb; }}
    .total-box {{ background: #f5f3ff; border: 2px solid #7c3aed; border-radius: 8px; padding: 16px 24px; margin-top: 24px; display: flex; justify-content: space-between; align-items: center; }}
    .total-box .label {{ font-size: 16px; font-weight: bold; }}
    .total-box .value {{ font-size: 24px; font-weight: bold; color: #7c3aed; }}
    .notes {{ margin-top: 24px; padding: 12px; background: #f9fafb; border-radius: 8px; color: #4b5563; }}
    .footer {{ margin-top: 48px; padding-top: 12px; border-top: 1px solid #e5e7eb; text-align: center; color: #9ca3af; font-size: 11px; }}
</style></head>
<body>
    <div class="header">
        <div>
            <div class="invoice-title">{labels['invoice']}</div>
            <div class="invoice-number">{labels['number']}: {invoice['invoice_number']}</div>
        </div>
        <div class="brand">BizTime</div>
    </div>
    <div class="meta">
        <div class="box">
            <h3>{labels['from']}</h3>
            <strong>{user['name']}</strong><br/>{user['email']}{f"<br/>{labels['business_number']}: {user.get('business_number')}" if user.get('business_number') else ""}
        </div>
        <div class="box">
            <h3>{labels['bill_to']}</h3>
            {client_html or "-"}
        </div>
    </div>
    <div class="dates">
        <p><strong>{labels['issue_date']}:</strong> {format_pdf_date(invoice.get('issue_date'))}</p>
        <p><strong>{labels['due_date']}:</strong> {format_pdf_date(invoice.get('due_date'))}</p>
        <p><strong>{labels['status']}:</strong> <span class="status">{status_label}</span></p>
    </div>
    {project_html}
    {items_html}
    <div class="total-box">
        <span class="label">{labels['total']}</span>
        <span class="value">{symbol}{float(invoice['amount']):,.2f}</span>
    </div>
    {notes_html}
    <div class="footer">{labels['footer']}</div>
</body>
</html>"""


@api_router.get("/invoices/{invoice_id}/pdf")
async def get_invoice_pdf(invoice_id: str, request: Request, lang: str = "he"):
    user = await get_current_user(request)

    invoice = await db.invoices.find_one(
        {"invoice_id": invoice_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    client_doc = None
    if invoice.get("client_id"):
        client_doc = await db.clients.find_one({"client_id": invoice["client_id"]}, {"_id": 0})
    project_doc = None
    if invoice.get("project_id"):
        project_doc = await db.projects.find_one({"project_id": invoice["project_id"]}, {"_id": 0})

    owner = await get_workspace_owner(user)
    owner_full = await db.users.find_one({"user_id": owner["user_id"]}, {"_id": 0}) or user
    html = build_invoice_html(invoice, client_doc, project_doc, owner_full, lang if lang in PDF_LABELS else "en")
    pdf_bytes = await run_in_threadpool(lambda: WeasyHTML(string=html).write_pdf())

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{invoice["invoice_number"]}.pdf"'}
    )


# ============= INVOICE EMAIL =============

EMAIL_LABELS = {
    "he": {
        "subject": "חשבונית", "greeting": "שלום", "intro": "מצורפת חשבונית מספר",
        "amount": "סכום לתשלום", "due": "תאריך לתשלום",
        "attached": "החשבונית המלאה מצורפת כקובץ PDF", "regards": "בברכה",
        "sent_via": "נשלח באמצעות BizTime"
    },
    "en": {
        "subject": "Invoice", "greeting": "Hello", "intro": "Please find attached invoice",
        "amount": "Amount Due", "due": "Due Date",
        "attached": "The full invoice is attached as a PDF file", "regards": "Best regards",
        "sent_via": "Sent via BizTime"
    }
}


def build_invoice_email_html(invoice, client, user, lang):
    labels = EMAIL_LABELS.get(lang, EMAIL_LABELS["en"])
    direction = "rtl" if lang == "he" else "ltr"
    align = "right" if lang == "he" else "left"
    symbol = CURRENCY_SYMBOLS.get(invoice.get("currency", "ILS"), invoice.get("currency", ""))
    return f"""
    <div dir="{direction}" style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; background: #f9fafb; padding: 24px;">
      <table width="100%" cellpadding="0" cellspacing="0" style="background: #ffffff; border-radius: 12px; overflow: hidden;">
        <tr><td style="background: #7c3aed; padding: 20px 24px;">
          <span style="color: #ffffff; font-size: 24px; font-weight: bold;">BizTime</span>
        </td></tr>
        <tr><td style="padding: 24px; text-align: {align};">
          <p style="font-size: 16px; color: #1f2937;">{labels['greeting']} {client['name']},</p>
          <p style="font-size: 14px; color: #4b5563;">{labels['intro']} <strong>{invoice['invoice_number']}</strong> ({user['name']}).</p>
          <table width="100%" cellpadding="8" cellspacing="0" style="background: #f5f3ff; border-radius: 8px; margin: 16px 0;">
            <tr>
              <td style="font-size: 14px; color: #4b5563; text-align: {align};">{labels['amount']}</td>
              <td style="font-size: 20px; font-weight: bold; color: #7c3aed; text-align: {'left' if lang == 'he' else 'right'};">{symbol}{float(invoice['amount']):,.2f}</td>
            </tr>
            {f'<tr><td style="font-size: 14px; color: #4b5563; text-align: {align};">{labels["due"]}</td><td style="font-size: 14px; color: #1f2937; text-align: {"left" if lang == "he" else "right"};">{format_pdf_date(invoice.get("due_date"))}</td></tr>' if invoice.get('due_date') else ''}
          </table>
          <p style="font-size: 13px; color: #6b7280;">{labels['attached']}.</p>
          <p style="font-size: 14px; color: #1f2937; margin-top: 24px;">{labels['regards']},<br/><strong>{user['name']}</strong></p>
        </td></tr>
        <tr><td style="padding: 12px 24px; border-top: 1px solid #e5e7eb; text-align: center;">
          <span style="font-size: 11px; color: #9ca3af;">{labels['sent_via']}</span>
        </td></tr>
      </table>
    </div>"""


class SendInvoiceRequest(BaseModel):
    lang: str = "he"


@api_router.post("/invoices/{invoice_id}/send")
async def send_invoice_email(invoice_id: str, send_req: SendInvoiceRequest, request: Request):
    user = await get_current_user(request)

    invoice = await db.invoices.find_one(
        {"invoice_id": invoice_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    if not invoice.get("client_id"):
        raise HTTPException(status_code=400, detail="Invoice has no client")
    client_doc = await db.clients.find_one({"client_id": invoice["client_id"]}, {"_id": 0})
    if not client_doc or not client_doc.get("email"):
        raise HTTPException(status_code=400, detail="Client has no email address")

    lang = send_req.lang if send_req.lang in EMAIL_LABELS else "en"
    pdf_lang = send_req.lang if send_req.lang in PDF_LABELS else "en"
    project_doc = None
    if invoice.get("project_id"):
        project_doc = await db.projects.find_one({"project_id": invoice["project_id"]}, {"_id": 0})

    pdf_html = build_invoice_html(invoice, client_doc, project_doc, user, pdf_lang)
    pdf_bytes = await run_in_threadpool(lambda: WeasyHTML(string=pdf_html).write_pdf())

    labels = EMAIL_LABELS[lang]
    owner = await get_workspace_owner(user)
    owner_doc = await db.users.find_one({"user_id": owner["user_id"]}, {"_id": 0})
    if not ((owner_doc or {}).get("email_settings") or {}).get("smtp_host"):
        raise HTTPException(status_code=400, detail="Business email not connected")

    try:
        channel = await send_business_email(
            owner_doc or owner,
            client_doc["email"],
            f"{labels['subject']} {invoice['invoice_number']} - {user['name']}",
            build_invoice_email_html(invoice, client_doc, user, lang),
            attachment={"filename": f"{invoice['invoice_number']}.pdf", "content": pdf_bytes}
        )
    except Exception as e:
        logging.getLogger(__name__).error(f"Failed to send invoice email: {e}")
        raise HTTPException(status_code=502, detail="Email sending failed")

    if invoice["status"] == "draft":
        await db.invoices.update_one(
            {"invoice_id": invoice_id},
            {"$set": {"status": "sent", "updated_at": datetime.now(timezone.utc)}}
        )

    return {"status": "sent", "channel": channel, "to": client_doc["email"]}


# ============= TEAM MANAGEMENT =============

class TeamMemberCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str = "member"  # member, manager


class TeamMemberUpdate(BaseModel):
    role: str


@api_router.get("/team")
async def get_team(request: Request):
    user = await get_current_user(request)
    ws = workspace_of(user)

    owner = await db.users.find_one(
        {"user_id": ws}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "role": 1, "created_at": 1})
    members = await db.users.find(
        {"owner_id": ws}, {"_id": 0, "user_id": 1, "name": 1, "email": 1, "role": 1, "created_at": 1}).to_list(200)

    result = []
    if owner:
        result.append({
            "user_id": owner["user_id"], "name": owner["name"], "email": owner["email"],
            "role": "owner", "is_owner": True, "created_at": owner.get("created_at")
        })
    for m in members:
        result.append({
            "user_id": m["user_id"], "name": m["name"], "email": m["email"],
            "role": m.get("role", "member"), "is_owner": False, "created_at": m.get("created_at")
        })
    return result


@api_router.post("/team")
async def add_team_member(member_data: TeamMemberCreate, request: Request):
    user = await get_current_user(request)
    if not can_manage_team(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    billing = await get_billing_for(user)
    if billing["plan"] == "pro":
        raise HTTPException(status_code=402, detail="Business plan required for team management")
    if not billing["is_active"]:
        raise HTTPException(status_code=402, detail="Subscription required")
    if member_data.role not in ("member", "manager"):
        raise HTTPException(status_code=400, detail="Invalid role")
    if len(member_data.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    # Enforce max 5 users per workspace (owner + up to 4 additional members)
    ws = workspace_of(user)
    current_members = await db.users.count_documents({"owner_id": ws})
    if current_members >= 4:
        raise HTTPException(status_code=403, detail="Team size limit reached: maximum of 5 users per workspace (owner + 4 members)")

    existing = await db.users.find_one({"email": member_data.email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    now = datetime.now(timezone.utc)
    new_member = {
        "user_id": f"user_{uuid.uuid4().hex[:12]}",
        "email": member_data.email,
        "password": hash_password(member_data.password),
        "name": member_data.name,
        "picture": None,
        "role": member_data.role,
        "owner_id": workspace_of(user),
        "language": user.get("language", "he"),
        "created_at": now
    }
    await db.users.insert_one(new_member)
    return {
        "user_id": new_member["user_id"], "name": new_member["name"],
        "email": new_member["email"], "role": new_member["role"], "is_owner": False,
        "created_at": now
    }


@api_router.put("/team/{member_id}")
async def update_team_member(member_id: str, member_data: TeamMemberUpdate, request: Request):
    user = await get_current_user(request)
    if not can_manage_team(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if member_data.role not in ("member", "manager"):
        raise HTTPException(status_code=400, detail="Invalid role")

    result = await db.users.update_one(
        {"user_id": member_id, "owner_id": workspace_of(user)},
        {"$set": {"role": member_data.role}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Team member not found")
    return {"message": "Role updated"}


@api_router.delete("/team/{member_id}")
async def remove_team_member(member_id: str, request: Request):
    user = await get_current_user(request)
    if not can_manage_team(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if member_id == user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot remove yourself")

    result = await db.users.delete_one({"user_id": member_id, "owner_id": workspace_of(user)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Team member not found")
    await db.user_sessions.delete_many({"user_id": member_id})
    return {"message": "Team member removed"}


# ============= PUBLIC PAYMENT LINK =============

@api_router.post("/invoices/{invoice_id}/share-link")
async def create_share_link(invoice_id: str, request: Request):
    user = await get_current_user(request)
    invoice = await db.invoices.find_one(
        {"invoice_id": invoice_id, "user_id": workspace_of(user)},
        {"_id": 0}
    )
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    share_token = invoice.get("share_token")
    if not share_token:
        share_token = uuid.uuid4().hex
        await db.invoices.update_one(
            {"invoice_id": invoice_id},
            {"$set": {"share_token": share_token}}
        )
    return {"share_token": share_token}


async def get_invoice_by_share_token(share_token: str) -> dict:
    invoice = await db.invoices.find_one({"share_token": share_token}, {"_id": 0})
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


@api_router.get("/public/pay/{share_token}")
async def get_public_invoice(share_token: str):
    invoice = await get_invoice_by_share_token(share_token)
    owner = await db.users.find_one({"user_id": invoice["user_id"]}, {"_id": 0})
    client_doc = None
    if invoice.get("client_id"):
        client_doc = await db.clients.find_one({"client_id": invoice["client_id"]}, {"_id": 0})
    return {
        "invoice_number": invoice["invoice_number"],
        "amount": invoice["amount"],
        "currency": invoice.get("currency", "ILS"),
        "status": invoice["status"],
        "due_date": invoice.get("due_date"),
        "notes": invoice.get("notes"),
        "business_name": owner["name"] if owner else "BizTime",
        "client_name": client_doc["name"] if client_doc else None,
        "payment_mode": PAYPAL_MODE if paypal_configured() else "demo"
    }


class PublicCreateOrderRequest(BaseModel):
    origin_url: str


@api_router.post("/public/pay/{share_token}/create-order")
async def public_create_order(share_token: str, order_req: PublicCreateOrderRequest):
    invoice = await get_invoice_by_share_token(share_token)
    if invoice["status"] == "paid":
        raise HTTPException(status_code=400, detail="Invoice already paid")

    amount = float(invoice["amount"])
    currency = invoice.get("currency", "ILS")
    now = datetime.now(timezone.utc)

    if not paypal_configured():
        order_id = f"DEMO-{uuid.uuid4().hex[:16].upper()}"
        await db.payment_transactions.insert_one({
            "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
            "user_id": invoice["user_id"],
            "invoice_id": invoice["invoice_id"],
            "provider": "paypal", "mode": "demo",
            "paypal_order_id": order_id,
            "amount": amount, "currency": currency, "status": "created",
            "source": "payment_link",
            "created_at": now.isoformat(), "updated_at": now.isoformat()
        })
        return {"demo": True, "order_id": order_id}

    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v2/checkout/orders",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "intent": "CAPTURE",
                "purchase_units": [{
                    "reference_id": invoice["invoice_id"],
                    "description": f"Invoice {invoice['invoice_number']}",
                    "amount": {"currency_code": currency, "value": f"{amount:.2f}"}
                }],
                "application_context": {
                    "brand_name": "BizTime",
                    "user_action": "PAY_NOW",
                    "return_url": f"{order_req.origin_url}/pay/{share_token}",
                    "cancel_url": f"{order_req.origin_url}/pay/{share_token}"
                }
            }
        )
    if resp.status_code not in (200, 201):
        logging.getLogger(__name__).error(f"PayPal public order creation failed: {resp.text}")
        raise HTTPException(status_code=502, detail="PayPal order creation failed")

    order = resp.json()
    approve_url = next(
        (link["href"] for link in order.get("links", []) if link.get("rel") in ("approve", "payer-action")),
        None
    )
    await db.payment_transactions.insert_one({
        "payment_id": f"pay_{uuid.uuid4().hex[:12]}",
        "user_id": invoice["user_id"],
        "invoice_id": invoice["invoice_id"],
        "provider": "paypal", "mode": PAYPAL_MODE,
        "paypal_order_id": order["id"],
        "amount": amount, "currency": currency, "status": "created",
        "source": "payment_link",
        "created_at": now.isoformat(), "updated_at": now.isoformat()
    })
    return {"demo": False, "order_id": order["id"], "approve_url": approve_url}


@api_router.post("/public/pay/{share_token}/capture-order")
async def public_capture_order(share_token: str, capture_req: CaptureOrderRequest):
    invoice = await get_invoice_by_share_token(share_token)
    txn = await db.payment_transactions.find_one(
        {"paypal_order_id": capture_req.order_id, "invoice_id": invoice["invoice_id"]},
        {"_id": 0}
    )
    if not txn:
        raise HTTPException(status_code=404, detail="Payment not found")
    if txn["status"] == "completed":
        return {"status": "COMPLETED", "already_captured": True}

    now = datetime.now(timezone.utc)
    if txn["mode"] == "demo":
        capture_status = "COMPLETED"
    else:
        token = await get_paypal_token()
        async with httpx.AsyncClient() as http:
            resp = await http.post(
                f"{PAYPAL_BASE}/v2/checkout/orders/{capture_req.order_id}/capture",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            )
        if resp.status_code not in (200, 201):
            logging.getLogger(__name__).error(f"PayPal public capture failed: {resp.text}")
            raise HTTPException(status_code=502, detail="PayPal capture failed")
        capture_status = resp.json().get("status", "FAILED")

    if capture_status == "COMPLETED":
        await db.payment_transactions.update_one(
            {"paypal_order_id": capture_req.order_id},
            {"$set": {"status": "completed", "updated_at": now.isoformat()}}
        )
        await db.invoices.update_one(
            {"invoice_id": txn["invoice_id"]},
            {"$set": {"status": "paid", "updated_at": now}}
        )
    return {"status": capture_status}


# ============= BILLING ROUTES =============

async def ensure_paypal_product() -> str:
    cfg = await db.paypal_config.find_one({"key": "product"}, {"_id": 0})
    if cfg:
        return cfg["paypal_id"]
    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/catalogs/products",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"name": "BizTime", "description": "BizTime - Business Resource & Time Management",
                  "type": "SERVICE", "category": "SOFTWARE"}
        )
    if resp.status_code not in (200, 201):
        logging.getLogger(__name__).error(f"PayPal product creation failed: {resp.text}")
        raise HTTPException(status_code=502, detail="PayPal product creation failed")
    product_id = resp.json()["id"]
    await db.paypal_config.insert_one({"key": "product", "paypal_id": product_id})
    return product_id


async def ensure_paypal_plan(plan_key: str) -> str:
    cfg = await db.paypal_config.find_one({"key": plan_key}, {"_id": 0})
    if cfg:
        return cfg["paypal_id"]
    plan_def = PLAN_DEFS[plan_key]
    product_id = await ensure_paypal_product()
    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/billing/plans",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "product_id": product_id,
                "name": plan_def["name"],
                "billing_cycles": [{
                    "frequency": {"interval_unit": plan_def["interval"], "interval_count": 1},
                    "tenure_type": "REGULAR", "sequence": 1, "total_cycles": 0,
                    "pricing_scheme": {"fixed_price": {"value": plan_def["price"], "currency_code": "ILS"}}
                }],
                "payment_preferences": {"auto_bill_outstanding": True, "payment_failure_threshold": 2}
            }
        )
    if resp.status_code not in (200, 201):
        logging.getLogger(__name__).error(f"PayPal plan creation failed: {resp.text}")
        raise HTTPException(status_code=502, detail="PayPal plan creation failed")
    plan_id = resp.json()["id"]
    await db.paypal_config.insert_one({"key": plan_key, "paypal_id": plan_id})
    return plan_id


@api_router.get("/billing/plans")
async def get_billing_plans():
    return {
        "plans": [
            {"key": "pro_monthly", "tier": "pro", "price": 49, "interval": "month", "currency": "ILS"},
            {"key": "pro_yearly", "tier": "pro", "price": 490, "interval": "year", "currency": "ILS"},
            {"key": "business_monthly", "tier": "business", "price": 99, "interval": "month", "currency": "ILS"},
            {"key": "business_yearly", "tier": "business", "price": 990, "interval": "year", "currency": "ILS"},
            {"key": "lifetime", "tier": "lifetime", "price": 3500, "interval": "once", "currency": "ILS"}
        ],
        "trial_days": 3,
        "trial_project_limit": TRIAL_PROJECT_LIMIT
    }


@api_router.get("/billing/status")
async def get_billing_status(request: Request):
    user = await get_current_user(request)
    billing = await get_billing_for(user)
    billing["is_owner"] = not is_team_member(user)
    return billing


class SubscribeRequest(BaseModel):
    plan_key: str
    origin_url: str


@api_router.post("/billing/subscribe")
async def billing_subscribe(sub_req: SubscribeRequest, request: Request):
    user = await get_current_user(request)
    if is_team_member(user):
        raise HTTPException(status_code=403, detail="Only the workspace owner can manage the subscription")
    if not paypal_configured():
        raise HTTPException(status_code=503, detail="Payments not configured")

    now = datetime.now(timezone.utc)

    if sub_req.plan_key == "lifetime":
        token = await get_paypal_token()
        async with httpx.AsyncClient() as http:
            resp = await http.post(
                f"{PAYPAL_BASE}/v2/checkout/orders",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={
                    "intent": "CAPTURE",
                    "purchase_units": [{
                        "reference_id": "biztime_lifetime",
                        "description": "BizTime Lifetime License",
                        "amount": {"currency_code": "ILS", "value": LIFETIME_PRICE}
                    }],
                    "application_context": {
                        "brand_name": "BizTime", "user_action": "PAY_NOW",
                        "return_url": f"{sub_req.origin_url}/billing/return?type=lifetime",
                        "cancel_url": f"{sub_req.origin_url}/billing"
                    }
                }
            )
        if resp.status_code not in (200, 201):
            logging.getLogger(__name__).error(f"PayPal lifetime order failed: {resp.text}")
            raise HTTPException(status_code=502, detail="PayPal order creation failed")
        order = resp.json()
        approve_url = next(
            (link["href"] for link in order.get("links", []) if link.get("rel") in ("approve", "payer-action")), None)
        await db.app_purchases.insert_one({
            "user_id": user["user_id"], "type": "lifetime", "paypal_order_id": order["id"],
            "amount": float(LIFETIME_PRICE), "currency": "ILS", "status": "created",
            "created_at": now.isoformat()
        })
        return {"approve_url": approve_url, "order_id": order["id"]}

    if sub_req.plan_key not in PLAN_DEFS:
        raise HTTPException(status_code=400, detail="Invalid plan")

    plan_id = await ensure_paypal_plan(sub_req.plan_key)
    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/billing/subscriptions",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "plan_id": plan_id,
                "custom_id": user["user_id"],
                "application_context": {
                    "brand_name": "BizTime", "user_action": "SUBSCRIBE_NOW",
                    "return_url": f"{sub_req.origin_url}/billing/return?type=subscription",
                    "cancel_url": f"{sub_req.origin_url}/billing"
                }
            }
        )
    if resp.status_code not in (200, 201):
        logging.getLogger(__name__).error(f"PayPal subscription creation failed: {resp.text}")
        raise HTTPException(status_code=502, detail="PayPal subscription creation failed")
    sub = resp.json()
    approve_url = next(
        (link["href"] for link in sub.get("links", []) if link.get("rel") in ("approve", "payer-action")), None)
    await db.app_purchases.insert_one({
        "user_id": user["user_id"], "type": "subscription", "plan_key": sub_req.plan_key,
        "tier": PLAN_DEFS[sub_req.plan_key]["tier"], "paypal_subscription_id": sub["id"],
        "status": "created", "created_at": now.isoformat()
    })
    return {"approve_url": approve_url, "subscription_id": sub["id"]}


class ConfirmRequest(BaseModel):
    subscription_id: Optional[str] = None
    order_id: Optional[str] = None


@api_router.post("/billing/confirm")
async def billing_confirm(confirm_req: ConfirmRequest, request: Request):
    user = await get_current_user(request)
    now = datetime.now(timezone.utc)

    if confirm_req.subscription_id:
        purchase = await db.app_purchases.find_one(
            {"paypal_subscription_id": confirm_req.subscription_id, "user_id": user["user_id"]}, {"_id": 0})
        if not purchase:
            raise HTTPException(status_code=404, detail="Subscription not found")
        token = await get_paypal_token()
        async with httpx.AsyncClient() as http:
            resp = await http.get(
                f"{PAYPAL_BASE}/v1/billing/subscriptions/{confirm_req.subscription_id}",
                headers={"Authorization": f"Bearer {token}"}
            )
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail="Failed to verify subscription")
        status = resp.json().get("status")
        if status in ("ACTIVE", "APPROVED"):
            await db.app_purchases.update_one(
                {"paypal_subscription_id": confirm_req.subscription_id},
                {"$set": {"status": "active", "activated_at": now.isoformat()}})
            await db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {"plan": purchase["tier"], "plan_key": purchase["plan_key"],
                          "paypal_subscription_id": confirm_req.subscription_id}})
            return {"status": "active", "plan": purchase["tier"]}
        return {"status": status.lower() if status else "unknown"}

    if confirm_req.order_id:
        purchase = await db.app_purchases.find_one(
            {"paypal_order_id": confirm_req.order_id, "user_id": user["user_id"]}, {"_id": 0})
        if not purchase:
            raise HTTPException(status_code=404, detail="Purchase not found")
        if purchase["status"] == "active":
            return {"status": "active", "plan": "lifetime"}
        token = await get_paypal_token()
        async with httpx.AsyncClient() as http:
            resp = await http.post(
                f"{PAYPAL_BASE}/v2/checkout/orders/{confirm_req.order_id}/capture",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            )
        if resp.status_code not in (200, 201):
            logging.getLogger(__name__).error(f"Lifetime capture failed: {resp.text}")
            raise HTTPException(status_code=502, detail="Payment capture failed")
        if resp.json().get("status") == "COMPLETED":
            await db.app_purchases.update_one(
                {"paypal_order_id": confirm_req.order_id},
                {"$set": {"status": "active", "activated_at": now.isoformat()}})
            await db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {"plan": "lifetime", "plan_key": "lifetime"}})
            return {"status": "active", "plan": "lifetime"}
        return {"status": "failed"}

    raise HTTPException(status_code=400, detail="subscription_id or order_id required")


@api_router.post("/billing/cancel")
async def billing_cancel(request: Request):
    user = await get_current_user(request)
    if is_team_member(user):
        raise HTTPException(status_code=403, detail="Only the workspace owner can manage the subscription")
    sub_id = user.get("paypal_subscription_id")
    if not sub_id or user.get("plan") not in ("pro", "business"):
        raise HTTPException(status_code=400, detail="No active subscription")

    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/billing/subscriptions/{sub_id}/cancel",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"reason": "User requested cancellation"}
        )
    if resp.status_code not in (204, 200):
        logging.getLogger(__name__).error(f"Subscription cancel failed: {resp.text}")
        raise HTTPException(status_code=502, detail="Failed to cancel subscription")

    now = datetime.now(timezone.utc)
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"plan": "trial", "trial_ends_at": now.isoformat()},
         "$unset": {"paypal_subscription_id": "", "plan_key": ""}})
    await db.app_purchases.update_one(
        {"paypal_subscription_id": sub_id},
        {"$set": {"status": "cancelled", "cancelled_at": now.isoformat()}})
    return {"status": "cancelled"}


# ============= PAYPAL WEBHOOKS =============

PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")

WEBHOOK_EVENT_TYPES = [
    "BILLING.SUBSCRIPTION.ACTIVATED",
    "BILLING.SUBSCRIPTION.CANCELLED",
    "BILLING.SUBSCRIPTION.SUSPENDED",
    "BILLING.SUBSCRIPTION.EXPIRED",
    "BILLING.SUBSCRIPTION.PAYMENT.FAILED",
    "PAYMENT.SALE.COMPLETED"
]

DOWNGRADE_EVENTS = {
    "BILLING.SUBSCRIPTION.CANCELLED",
    "BILLING.SUBSCRIPTION.SUSPENDED",
    "BILLING.SUBSCRIPTION.EXPIRED"
}


async def ensure_paypal_webhook():
    if not (paypal_configured() and PUBLIC_BASE_URL):
        return
    url = f"{PUBLIC_BASE_URL}/api/webhooks/paypal"
    cfg = await db.paypal_config.find_one({"key": "webhook"}, {"_id": 0})
    if cfg and cfg.get("url") == url:
        return
    token = await get_paypal_token()
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    async with httpx.AsyncClient() as http:
        resp = await http.get(f"{PAYPAL_BASE}/v1/notifications/webhooks", headers=headers)
        existing = next((h for h in resp.json().get("webhooks", []) if h.get("url") == url), None) if resp.status_code == 200 else None
        if existing:
            webhook_id = existing["id"]
        else:
            resp = await http.post(
                f"{PAYPAL_BASE}/v1/notifications/webhooks",
                headers=headers,
                json={"url": url, "event_types": [{"name": n} for n in WEBHOOK_EVENT_TYPES]}
            )
            if resp.status_code not in (200, 201):
                logging.getLogger(__name__).error(f"PayPal webhook registration failed: {resp.text}")
                return
            webhook_id = resp.json()["id"]
    await db.paypal_config.update_one(
        {"key": "webhook"},
        {"$set": {"paypal_id": webhook_id, "url": url}},
        upsert=True
    )
    logging.getLogger(__name__).info(f"PayPal webhook registered: {webhook_id} -> {url}")


@api_router.post("/webhooks/paypal")
async def paypal_webhook(request: Request):
    body = await request.json()
    cfg = await db.paypal_config.find_one({"key": "webhook"}, {"_id": 0})
    if not cfg:
        raise HTTPException(status_code=400, detail="Webhook not configured")

    token = await get_paypal_token()
    async with httpx.AsyncClient() as http:
        resp = await http.post(
            f"{PAYPAL_BASE}/v1/notifications/verify-webhook-signature",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={
                "transmission_id": request.headers.get("paypal-transmission-id"),
                "transmission_time": request.headers.get("paypal-transmission-time"),
                "cert_url": request.headers.get("paypal-cert-url"),
                "auth_algo": request.headers.get("paypal-auth-algo"),
                "transmission_sig": request.headers.get("paypal-transmission-sig"),
                "webhook_id": cfg["paypal_id"],
                "webhook_event": body
            }
        )
    if resp.status_code != 200 or resp.json().get("verification_status") != "SUCCESS":
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = body.get("event_type", "")
    resource = body.get("resource", {}) or {}
    resource_id = resource.get("id")
    now = datetime.now(timezone.utc).isoformat()

    await db.webhook_events.insert_one({
        "event_id": body.get("id"),
        "event_type": event_type,
        "resource_id": resource_id,
        "received_at": now
    })

    if event_type in DOWNGRADE_EVENTS and resource_id:
        user_doc = await db.users.find_one({"paypal_subscription_id": resource_id}, {"_id": 0})
        if user_doc:
            await db.users.update_one(
                {"user_id": user_doc["user_id"]},
                {"$set": {"plan": "trial", "trial_ends_at": now},
                 "$unset": {"paypal_subscription_id": "", "plan_key": ""}}
            )
            logging.getLogger(__name__).info(f"Downgraded user {user_doc['user_id']} due to {event_type}")
        await db.app_purchases.update_one(
            {"paypal_subscription_id": resource_id},
            {"$set": {"status": event_type.split(".")[-1].lower(), "updated_at": now}}
        )

    elif event_type == "BILLING.SUBSCRIPTION.PAYMENT.FAILED" and resource_id:
        await db.app_purchases.update_one(
            {"paypal_subscription_id": resource_id},
            {"$set": {"last_payment_failed_at": now}}
        )

    elif event_type == "BILLING.SUBSCRIPTION.ACTIVATED" and resource_id:
        purchase = await db.app_purchases.find_one({"paypal_subscription_id": resource_id}, {"_id": 0})
        if purchase and purchase.get("status") != "active":
            await db.app_purchases.update_one(
                {"paypal_subscription_id": resource_id},
                {"$set": {"status": "active", "activated_at": now}}
            )
            await db.users.update_one(
                {"user_id": purchase["user_id"]},
                {"$set": {"plan": purchase["tier"], "plan_key": purchase["plan_key"],
                          "paypal_subscription_id": resource_id}}
            )

    return {"status": "ok"}


# ============= BUSINESS EMAIL (SMTP) SETTINGS =============

_smtp_fernet = Fernet(os.environ["SMTP_ENC_KEY"].encode()) if os.environ.get("SMTP_ENC_KEY") else None


def encrypt_secret(value: str) -> str:
    return _smtp_fernet.encrypt(value.encode()).decode() if _smtp_fernet else value


def decrypt_secret(value: str) -> str:
    if not _smtp_fernet:
        return value
    try:
        return _smtp_fernet.decrypt(value.encode()).decode()
    except Exception:
        return value


async def send_email_smtp(settings: dict, to: str, subject: str, html: str, attachment: dict = None):
    msg = MIMEMultipart()
    sender_name = settings.get("sender_name") or "BizTime"
    msg["From"] = f"{sender_name} <{settings['smtp_user']}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(html, "html", "utf-8"))
    if attachment:
        part = MIMEApplication(attachment["content"], _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=attachment["filename"])
        msg.attach(part)
    port = int(settings.get("smtp_port", 587))
    await aiosmtplib.send(
        msg,
        hostname=settings["smtp_host"],
        port=port,
        username=settings["smtp_user"],
        password=decrypt_secret(settings["smtp_password"]),
        start_tls=(port != 465),
        use_tls=(port == 465),
        timeout=15
    )


async def send_business_email(owner: dict, to: str, subject: str, html: str, attachment: dict = None) -> str:
    """Send from the business's own connected SMTP email only."""
    es = owner.get("email_settings")
    if not (es and es.get("smtp_host")):
        raise HTTPException(status_code=400, detail="Business email not connected")
    await send_email_smtp(es, to, subject, html, attachment)
    return "smtp"


class EmailSettingsIn(BaseModel):
    smtp_host: str
    smtp_port: int = 587
    smtp_user: EmailStr
    smtp_password: str
    sender_name: Optional[str] = None


@api_router.get("/settings/email")
async def get_email_settings(request: Request):
    user = await get_current_user(request)
    owner = await get_workspace_owner(user)
    owner_doc = await db.users.find_one({"user_id": owner["user_id"]}, {"_id": 0, "email_settings": 1})
    es = (owner_doc or {}).get("email_settings")
    if not es:
        return {"configured": False}
    return {
        "configured": True,
        "smtp_host": es["smtp_host"],
        "smtp_port": es["smtp_port"],
        "smtp_user": es["smtp_user"],
        "sender_name": es.get("sender_name")
    }


@api_router.post("/settings/email")
async def save_email_settings(settings_in: EmailSettingsIn, request: Request):
    user = await get_current_user(request)
    if is_team_member(user) and user.get("role") != "manager":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    ws = workspace_of(user)
    data = settings_in.model_dump()
    data["smtp_password"] = encrypt_secret(data["smtp_password"])
    await db.users.update_one(
        {"user_id": ws},
        {"$set": {"email_settings": data}}
    )
    return {"configured": True}


@api_router.delete("/settings/email")
async def delete_email_settings(request: Request):
    user = await get_current_user(request)
    if is_team_member(user) and user.get("role") != "manager":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    await db.users.update_one({"user_id": workspace_of(user)}, {"$unset": {"email_settings": ""}})
    return {"configured": False}


class BusinessSettingsIn(BaseModel):
    business_number: Optional[str] = None
    alerts_email: Optional[EmailStr] = None


@api_router.get("/settings/business")
async def get_business_settings(request: Request):
    user = await get_current_user(request)
    owner = await get_workspace_owner(user)
    owner_doc = await db.users.find_one(
        {"user_id": owner["user_id"]}, {"_id": 0, "business_number": 1, "alerts_email": 1, "email": 1})
    return {
        "business_number": (owner_doc or {}).get("business_number"),
        "alerts_email": (owner_doc or {}).get("alerts_email"),
        "default_alerts_email": (owner_doc or {}).get("email")
    }


@api_router.put("/settings/business")
async def save_business_settings(settings_in: BusinessSettingsIn, request: Request):
    user = await get_current_user(request)
    if is_team_member(user) and user.get("role") != "manager":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    await db.users.update_one(
        {"user_id": workspace_of(user)},
        {"$set": {
            "business_number": settings_in.business_number or None,
            "alerts_email": settings_in.alerts_email
        }}
    )
    return {"saved": True}


@api_router.post("/settings/email/test")
async def test_email_settings(request: Request):
    user = await get_current_user(request)
    owner = await get_workspace_owner(user)
    owner_doc = await db.users.find_one({"user_id": owner["user_id"]}, {"_id": 0})
    es = (owner_doc or {}).get("email_settings")
    if not es:
        raise HTTPException(status_code=400, detail="Email not configured")
    try:
        await send_email_smtp(
            es, owner_doc["email"],
            "BizTime - בדיקת חיבור מייל / Email Connection Test",
            "<p>החיבור עובד! המיילים מהמערכת יישלחו מהכתובת הזו.<br/>Your email connection works! System emails will be sent from this address.</p>"
        )
    except Exception as e:
        logging.getLogger(__name__).error(f"SMTP test failed: {e}")
        raise HTTPException(status_code=502, detail=f"SMTP test failed: {str(e)[:200]}")
    return {"status": "sent", "to": owner_doc["email"]}


# ============= OVERDUE INVOICE AUTOMATION =============

ALERT_LABELS = {
    "he": {
        "subject": "התראת גבייה: חשבוניות באיחור",
        "title": "חשבוניות שעברו את מועד התשלום",
        "intro": "החשבוניות הבאות עברו את מועד התשלום ולא סומנו כשולמו:",
        "client": "לקוח", "invoice": "חשבונית", "amount": "סכום", "due": "מועד תשלום",
        "footer": "התראה אוטומטית ממערכת BizTime"
    },
    "en": {
        "subject": "Collection Alert: Overdue Invoices",
        "title": "Invoices Past Due Date",
        "intro": "The following invoices are past their due date and have not been marked as paid:",
        "client": "Client", "invoice": "Invoice", "amount": "Amount", "due": "Due Date",
        "footer": "Automatic alert from BizTime"
    }
}


PRE_DUE_LABELS = {
    "he": {
        "subject": "תזכורת ידידותית: חשבונית לתשלום בעוד 3 ימים",
        "greeting": "שלום",
        "intro": "רצינו להזכיר בעדינות שמועד התשלום של החשבונית הבאה מתקרב (בעוד 3 ימים):",
        "invoice": "חשבונית", "amount": "סכום לתשלום", "due": "מועד תשלום",
        "closing": "אם החשבונית כבר שולמה - תודה רבה, אנא התעלמו מהודעה זו.",
        "regards": "תודה מראש",
        "footer": "תזכורת אוטומטית ממערכת BizTime"
    },
    "en": {
        "subject": "Friendly reminder: Invoice due in 3 days",
        "greeting": "Hello",
        "intro": "This is a gentle reminder that the following invoice is due in 3 days:",
        "invoice": "Invoice", "amount": "Amount Due", "due": "Due Date",
        "closing": "If the invoice has already been paid — thank you, and please disregard this message.",
        "regards": "Thanks in advance",
        "footer": "Automatic reminder from BizTime"
    }
}


def build_pre_due_reminder_html(invoice: dict, client: dict, owner: dict, lang: str) -> str:
    labels = PRE_DUE_LABELS.get(lang, PRE_DUE_LABELS["en"])
    direction = "rtl" if lang == "he" else "ltr"
    align = "right" if lang == "he" else "left"
    symbol = CURRENCY_SYMBOLS.get(invoice.get("currency", "ILS"), invoice.get("currency", ""))
    business_name = owner.get("name") or "BizTime"
    return f"""
    <div dir="{direction}" style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;background:#f9fafb;padding:24px;">
      <table width="100%" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;">
        <tr><td style="background:#7c3aed;padding:18px 24px;">
          <span style="color:#fff;font-size:20px;font-weight:bold;">{business_name}</span>
        </td></tr>
        <tr><td style="padding:24px;text-align:{align};">
          <p style="font-size:16px;color:#1f2937;">{labels['greeting']} {client.get('name','')},</p>
          <p style="font-size:14px;color:#4b5563;">{labels['intro']}</p>
          <table width="100%" cellpadding="8" cellspacing="0" style="background:#f5f3ff;border-radius:8px;margin:16px 0;font-size:14px;">
            <tr>
              <td style="color:#4b5563;text-align:{align};">{labels['invoice']}</td>
              <td style="color:#1f2937;font-weight:bold;text-align:{'left' if lang == 'he' else 'right'};">{invoice['invoice_number']}</td>
            </tr>
            <tr>
              <td style="color:#4b5563;text-align:{align};">{labels['amount']}</td>
              <td style="color:#7c3aed;font-weight:bold;font-size:18px;text-align:{'left' if lang == 'he' else 'right'};">{symbol}{float(invoice['amount']):,.2f}</td>
            </tr>
            <tr>
              <td style="color:#4b5563;text-align:{align};">{labels['due']}</td>
              <td style="color:#1f2937;text-align:{'left' if lang == 'he' else 'right'};">{format_pdf_date(invoice.get('due_date'))}</td>
            </tr>
          </table>
          <p style="font-size:13px;color:#6b7280;">{labels['closing']}</p>
          <p style="font-size:14px;color:#1f2937;margin-top:24px;">{labels['regards']},<br/><strong>{business_name}</strong></p>
        </td></tr>
        <tr><td style="padding:12px 24px;border-top:1px solid #e5e7eb;text-align:center;">
          <span style="font-size:11px;color:#9ca3af;">{labels['footer']}</span>
        </td></tr>
      </table>
    </div>"""


def build_overdue_alert_html(invoices: list, clients_map: dict, lang: str) -> str:
    labels = ALERT_LABELS.get(lang, ALERT_LABELS["he"])
    direction = "rtl" if lang == "he" else "ltr"
    align = "right" if lang == "he" else "left"
    rows = ""
    for inv in invoices:
        symbol = CURRENCY_SYMBOLS.get(inv.get("currency", "ILS"), "")
        client_name = clients_map.get(inv.get("client_id"), "-")
        rows += f"""<tr>
          <td style="padding:8px;border-bottom:1px solid #eee;">{client_name}</td>
          <td style="padding:8px;border-bottom:1px solid #eee;">{inv['invoice_number']}</td>
          <td style="padding:8px;border-bottom:1px solid #eee;font-weight:bold;">{symbol}{float(inv['amount']):,.2f}</td>
          <td style="padding:8px;border-bottom:1px solid #eee;color:#dc2626;">{format_pdf_date(inv.get('due_date'))}</td>
        </tr>"""
    return f"""
    <div dir="{direction}" style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;background:#f9fafb;padding:24px;">
      <table width="100%" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:12px;overflow:hidden;">
        <tr><td style="background:#dc2626;padding:18px 24px;">
          <span style="color:#fff;font-size:20px;font-weight:bold;">⚠ {labels['title']}</span>
        </td></tr>
        <tr><td style="padding:24px;text-align:{align};">
          <p style="color:#4b5563;font-size:14px;">{labels['intro']}</p>
          <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:12px;font-size:13px;text-align:{align};">
            <tr style="background:#f3f4f6;">
              <th style="padding:8px;">{labels['client']}</th><th style="padding:8px;">{labels['invoice']}</th>
              <th style="padding:8px;">{labels['amount']}</th><th style="padding:8px;">{labels['due']}</th>
            </tr>
            {rows}
          </table>
        </td></tr>
        <tr><td style="padding:12px 24px;border-top:1px solid #e5e7eb;text-align:center;">
          <span style="font-size:11px;color:#9ca3af;">{labels['footer']}</span>
        </td></tr>
      </table>
    </div>"""


def parse_due(value) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value


async def run_overdue_scan() -> dict:
    now = datetime.now(timezone.utc)

    candidates = await db.invoices.find(
        {"status": {"$in": ["draft", "sent"]}, "due_date": {"$ne": None}}, {"_id": 0}
    ).to_list(2000)
    newly_overdue = [inv["invoice_id"] for inv in candidates
                     if parse_due(inv.get("due_date")) and parse_due(inv["due_date"]) < now]
    if newly_overdue:
        await db.invoices.update_many(
            {"invoice_id": {"$in": newly_overdue}},
            {"$set": {"status": "overdue", "updated_at": now}}
        )

    # 3-day pre-due friendly reminder to clients
    pre_due_sent_count = 0
    reminder_target_start = (now + timedelta(days=3)).replace(hour=0, minute=0, second=0, microsecond=0)
    reminder_target_end = reminder_target_start + timedelta(days=1)
    upcoming = await db.invoices.find(
        {"status": {"$in": ["draft", "sent"]}, "pre_due_sent": {"$ne": True}, "due_date": {"$ne": None}},
        {"_id": 0}
    ).to_list(2000)
    for inv in upcoming:
        due = parse_due(inv.get("due_date"))
        if not due or not (reminder_target_start <= due < reminder_target_end):
            continue
        if not inv.get("client_id"):
            continue
        client_doc = await db.clients.find_one({"client_id": inv["client_id"]}, {"_id": 0})
        if not client_doc or not client_doc.get("email"):
            continue
        owner = await db.users.find_one({"user_id": inv["user_id"]}, {"_id": 0})
        if not owner:
            continue
        if not (owner.get("email_settings") or {}).get("smtp_host"):
            continue  # business email not connected - skip, will retry next scan
        lang = owner.get("language") if owner.get("language") in PRE_DUE_LABELS else "en"
        labels = PRE_DUE_LABELS[lang]
        html = build_pre_due_reminder_html(inv, client_doc, owner, lang)
        try:
            await send_business_email(
                owner, client_doc["email"],
                f"{labels['subject']} - {inv['invoice_number']}",
                html
            )
            await db.invoices.update_one(
                {"invoice_id": inv["invoice_id"]},
                {"$set": {"pre_due_sent": True, "pre_due_sent_at": now.isoformat()}}
            )
            pre_due_sent_count += 1
        except Exception as e:
            logging.getLogger(__name__).error(f"Pre-due reminder to {client_doc['email']} failed: {e}")

    pending = await db.invoices.find(
        {"status": "overdue", "overdue_alert_sent": {"$ne": True}}, {"_id": 0}
    ).to_list(1000)
    by_workspace = {}
    for inv in pending:
        by_workspace.setdefault(inv["user_id"], []).append(inv)

    alerts_sent = 0
    for ws, invs in by_workspace.items():
        owner = await db.users.find_one({"user_id": ws}, {"_id": 0})
        if not owner:
            continue
        if not (owner.get("email_settings") or {}).get("smtp_host"):
            continue  # business email not connected - skip alerts, invoices stay flagged for retry
        client_ids = list({i.get("client_id") for i in invs if i.get("client_id")})
        clients = await db.clients.find(
            {"client_id": {"$in": client_ids}}, {"_id": 0, "client_id": 1, "name": 1}).to_list(500)
        clients_map = {c["client_id"]: c["name"] for c in clients}
        lang = owner.get("language") if owner.get("language") in ALERT_LABELS else "he"
        labels = ALERT_LABELS[lang]
        html = build_overdue_alert_html(invs, clients_map, lang)

        recipients = [owner.get("alerts_email") or owner["email"]]
        managers = await db.users.find(
            {"owner_id": ws, "role": "manager"}, {"_id": 0, "email": 1}).to_list(50)
        recipients += [m["email"] for m in managers]

        sent_any = False
        for recipient in recipients:
            try:
                await send_business_email(owner, recipient, labels["subject"], html)
                alerts_sent += 1
                sent_any = True
            except Exception as e:
                logging.getLogger(__name__).error(f"Overdue alert to {recipient} failed: {e}")
        if sent_any:
            await db.invoices.update_many(
                {"invoice_id": {"$in": [i["invoice_id"] for i in invs]}},
                {"$set": {"overdue_alert_sent": True}}
            )

    return {"marked_overdue": len(newly_overdue), "alerts_sent": alerts_sent, "pre_due_sent": pre_due_sent_count}


@api_router.post("/alerts/run-overdue-scan")
async def trigger_overdue_scan(request: Request):
    user = await get_current_user(request)
    if is_team_member(user) and user.get("role") != "manager":
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    return await run_overdue_scan()


async def overdue_scheduler():
    while True:
        try:
            result = await run_overdue_scan()
            if result["marked_overdue"] or result["alerts_sent"] or result.get("pre_due_sent"):
                logging.getLogger(__name__).info(f"Overdue scan: {result}")
        except Exception as e:
            logging.getLogger(__name__).error(f"Overdue scheduler error: {e}")
        await asyncio.sleep(3600)


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def register_paypal_webhook():
    try:
        await ensure_paypal_webhook()
    except Exception as e:
        logging.getLogger(__name__).error(f"Webhook registration error: {e}")
    asyncio.create_task(overdue_scheduler())


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
