#!/usr/bin/env python3
"""
Seed script to create initial admin user
"""
import asyncio
import sys
import os
from pathlib import Path
from datetime import datetime, timezone
import bcrypt
import uuid

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

# Load environment
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

async def seed_admin():
    """Create admin user if doesn't exist"""
    # Connect to MongoDB
    mongo_url = os.environ['MONGO_URL']
    client = AsyncIOMotorClient(mongo_url)
    db = client[os.environ['DB_NAME']]
    
    admin_email = "admin@biztime.com"
    admin_password = "Admin123!"
    
    # Check if admin exists
    existing_admin = await db.users.find_one({"email": admin_email})
    
    if existing_admin:
        print(f"✅ Admin user already exists: {admin_email}")
        client.close()
        return
    
    # Create admin user
    user_id = f"user_{uuid.uuid4().hex[:12]}"
    hashed_password = bcrypt.hashpw(admin_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    admin_doc = {
        "user_id": user_id,
        "email": admin_email,
        "password": hashed_password,
        "name": "Admin User",
        "picture": None,
        "role": "admin",
        "language": "he",
        "created_at": datetime.now(timezone.utc)
    }
    
    await db.users.insert_one(admin_doc)
    
    print(f"✅ Admin user created successfully!")
    print(f"   Email: {admin_email}")
    print(f"   Password: {admin_password}")
    print(f"   User ID: {user_id}")
    
    client.close()

if __name__ == "__main__":
    asyncio.run(seed_admin())
