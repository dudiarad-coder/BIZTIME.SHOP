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
    created_at: datetime
    updated_at: datetime

class ClientCreate(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None

class ClientUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    address: Optional[str] = None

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
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return projects

@api_router.post("/projects", response_model=ProjectBase)
async def create_project(project_data: ProjectCreate, request: Request):
    """Create new project"""
    user = await get_current_user(request)
    
    project_id = f"proj_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    project_doc = {
        "project_id": project_id,
        "user_id": user["user_id"],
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
        {"project_id": project_id, "user_id": user["user_id"]},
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
    
    result = await db.projects.delete_one(
        {"project_id": project_id, "user_id": user["user_id"]}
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
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return clients

@api_router.post("/clients", response_model=ClientBase)
async def create_client(client_data: ClientCreate, request: Request):
    """Create new client"""
    user = await get_current_user(request)
    
    client_id = f"client_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    client_doc = {
        "client_id": client_id,
        "user_id": user["user_id"],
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
        {"client_id": client_id, "user_id": user["user_id"]},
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
    
    result = await db.clients.delete_one(
        {"client_id": client_id, "user_id": user["user_id"]}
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
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).sort("created_at", -1).to_list(1000)
    
    return invoices

@api_router.post("/invoices", response_model=InvoiceBase)
async def create_invoice(invoice_data: InvoiceCreate, request: Request):
    """Create new invoice"""
    user = await get_current_user(request)
    
    invoice_id = f"inv_{uuid.uuid4().hex[:12]}"
    now = datetime.now(timezone.utc)
    
    # Generate invoice number
    invoice_count = await db.invoices.count_documents({"user_id": user["user_id"]})
    invoice_number = f"INV-{invoice_count + 1:05d}"
    
    invoice_doc = {
        "invoice_id": invoice_id,
        "user_id": user["user_id"],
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
        {"invoice_id": invoice_id, "user_id": user["user_id"]},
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
    
    result = await db.invoices.delete_one(
        {"invoice_id": invoice_id, "user_id": user["user_id"]}
    )
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    return {"message": "Invoice deleted successfully"}


# ============= DASHBOARD ROUTES =============

@api_router.get("/dashboard/stats", response_model=DashboardStats)
async def get_dashboard_stats(request: Request):
    """Get dashboard statistics"""
    user = await get_current_user(request)
    user_id = user["user_id"]
    
    # Count projects
    total_projects = await db.projects.count_documents({"user_id": user_id})
    active_projects = await db.projects.count_documents({"user_id": user_id, "status": "active"})
    completed_projects = await db.projects.count_documents({"user_id": user_id, "status": "completed"})
    
    # Count clients
    total_clients = await db.clients.count_documents({"user_id": user_id})
    
    # Calculate revenue
    invoices = await db.invoices.find({"user_id": user_id}, {"_id": 0}).to_list(1000)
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

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
