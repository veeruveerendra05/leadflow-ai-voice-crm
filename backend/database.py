import os
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from pymongo import MongoClient, ASCENDING
from pymongo.database import Database
from pymongo.collection import Collection
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger("leadflow_db")

MONGODB_URI = os.getenv("MONGODB_URI", "").strip()
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "leadflow_db").strip()

_client: Optional[MongoClient] = None
_mongo_available: Optional[bool] = None

# In-memory fallback stores for high resilience
_in_memory_leads: Dict[str, Dict[str, Any]] = {}
_in_memory_followups: Dict[str, Dict[str, Any]] = {}
_in_memory_activities: List[Dict[str, Any]] = []
_in_memory_notes: Dict[str, Dict[str, Any]] = {}


def get_client() -> Optional[MongoClient]:
    """
    Get or initialize a cached PyMongo client instance.
    Uses a 3-second server selection timeout for responsive health checking.
    """
    global _client, _mongo_available
    if not MONGODB_URI or "<db_password>" in MONGODB_URI or "<" in MONGODB_URI:
        _mongo_available = False
        return None
    
    if _client is None:
        try:
            _client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000)
            _client.admin.command("ping")
            _mongo_available = True
            logger.info("Connected to MongoDB Atlas database [%s]", MONGODB_DB_NAME)
            init_indexes(_client[MONGODB_DB_NAME])
        except Exception as e:
            _mongo_available = False
            logger.warning("MongoDB Atlas not currently reachable: %s", str(e).split("@")[-1] if "@" in str(e) else "Connection failed")
            return None
    return _client


def is_mongo_connected() -> bool:
    """Returns True if live MongoDB Atlas connection is verified."""
    global _mongo_available
    if _mongo_available is not None:
        return _mongo_available
    client = get_client()
    return client is not None


def get_database() -> Optional[Database]:
    """Get active MongoDB database instance if connected."""
    client = get_client()
    if client is None:
        return None
    return client[MONGODB_DB_NAME]


def init_indexes(db: Database):
    """Ensure indexes on users, leads, followups, and activities."""
    try:
        db["users"].create_index([("user_id", ASCENDING)], unique=True)
        db["users"].create_index([("email", ASCENDING)], unique=True)
        db["leads"].create_index([("lead_id", ASCENDING)], unique=True)
        db["leads"].create_index([("user_id", ASCENDING), ("lead_id", ASCENDING)])
        db["leads"].create_index([("user_id", ASCENDING), ("customer_name", ASCENDING)])
        db["leads"].create_index([("user_id", ASCENDING), ("status", ASCENDING)])
        db["followups"].create_index([("followup_id", ASCENDING)], unique=True)
        db["followups"].create_index([("user_id", ASCENDING), ("scheduled_at", ASCENDING)])
        db["activities"].create_index([("activity_id", ASCENDING)], unique=True)
        db["activities"].create_index([("user_id", ASCENDING), ("created_at", -1)])
        db["notes"].create_index([("note_id", ASCENDING)], unique=True)
        db["notes"].create_index([("user_id", ASCENDING), ("created_at", -1)])
        db["notes"].create_index([("user_id", ASCENDING), ("lead_id", ASCENDING)])
    except Exception as e:
        logger.warning("Could not initialize indexes: %s", str(e))


def get_users_collection() -> Optional[Collection]:
    db = get_database()
    return db["users"] if db is not None else None


def get_leads_collection() -> Optional[Collection]:
    db = get_database()
    return db["leads"] if db is not None else None


def get_followups_collection() -> Optional[Collection]:
    db = get_database()
    return db["followups"] if db is not None else None


def get_activities_collection() -> Optional[Collection]:
    db = get_database()
    return db["activities"] if db is not None else None


def get_notes_collection() -> Optional[Collection]:
    db = get_database()
    return db["notes"] if db is not None else None


def check_mongo_connection() -> Dict[str, Any]:
    """
    Checks MongoDB connectivity safely without leaking credentials.
    Clearly distinguishes persistent MongoDB Atlas storage from temporary demo storage.
    """
    if not MONGODB_URI:
        return {
            "connected": False,
            "configured": False,
            "database": MONGODB_DB_NAME,
            "storage_type": "temporary_demo_storage",
            "is_persistent": False,
            "message": "MONGODB_URI is not set in backend/.env. Operating in temporary in-memory demo storage mode."
        }

    if "<db_password>" in MONGODB_URI or "<" in MONGODB_URI:
        return {
            "connected": False,
            "configured": True,
            "database": MONGODB_DB_NAME,
            "storage_type": "temporary_demo_storage",
            "is_persistent": False,
            "message": "MONGODB_URI contains '<db_password>' placeholder. Replace with your actual MongoDB Atlas password in backend/.env to enable persistent storage. Operating in temporary in-memory demo storage mode."
        }

    try:
        client = get_client()
        if client is None:
            return {
                "connected": False,
                "configured": True,
                "database": MONGODB_DB_NAME,
                "storage_type": "temporary_demo_storage",
                "is_persistent": False,
                "message": "MongoDB client could not connect. Check network access or credentials. Operating in temporary in-memory demo storage mode."
            }
        
        client.admin.command("ping")
        return {
            "connected": True,
            "configured": True,
            "database": MONGODB_DB_NAME,
            "storage_type": "persistent_mongodb",
            "is_persistent": True,
            "message": f"Successfully connected to MongoDB Atlas database [{MONGODB_DB_NAME}]. All writes are permanently stored."
        }
    except Exception as e:
        err_type = type(e).__name__
        err_str = str(e).lower()
        if "auth" in err_str or "operationfailure" in err_type.lower():
            reason = "Authentication failed. Please verify your MongoDB Atlas database user password in backend/.env."
        elif "timeout" in err_str or "serverselection" in err_type.lower():
            reason = "Connection timed out. Please verify that your current IP is whitelisted in MongoDB Atlas Network Access (0.0.0.0/0)."
        else:
            reason = "Could not reach MongoDB Atlas cluster. Please check connection string format."

        return {
            "connected": False,
            "configured": True,
            "database": MONGODB_DB_NAME,
            "storage_type": "temporary_demo_storage",
            "is_persistent": False,
            "message": f"MongoDB Atlas connection check failed: {reason} Operating in temporary in-memory demo storage mode."
        }


def close_mongo_connection():
    """Closes MongoDB connection cleanly."""
    global _client, _mongo_available
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass
        _client = None
        _mongo_available = None


# Seed Initial Realistic Real Estate Broker Data (Disabled by default in production)
def seed_demo_records_if_empty(force: bool = False):
    """
    Seeds initial real estate leads and followups only if explicitly enabled via
    ENABLE_DEMO_SEEDING=true in backend/.env or force=True.
    Disabled by default for true real-world multi-tenant operation.
    """
    global _in_memory_leads, _in_memory_followups, _in_memory_activities

    if not force and os.getenv("ENABLE_DEMO_SEEDING", "false").lower() != "true":
        logger.info("Demo data auto-seeding is disabled. Operating in pure user-owned data mode.")
        return

    demo_leads = [
        {
            "lead_id": "LEAD-101",
            "user_id": "broker_1",
            "customer_name": "Srinivas Rao Garu",
            "phone": "+91 98480 12345",
            "property_type": "Apartment",
            "configuration": "3 BHK",
            "location": "Madhapur, Hyderabad",
            "budget_inr": 13500000,
            "budget_formatted": "₹1.35 Cr",
            "requirements": "East-facing, Gated community with clubhouse, Sunday site visit",
            "status": "HOT",
            "source": "Wispr Flow Note",
            "language": "Tenglish",
            "created_at": "2026-11-28T10:30:00+05:30",
            "updated_at": "2026-11-28T10:30:00+05:30"
        },
        {
            "lead_id": "LEAD-102",
            "user_id": "broker_1",
            "customer_name": "Amit Patel",
            "phone": "+91 94401 67890",
            "property_type": "Commercial",
            "configuration": "Shop / Showroom",
            "location": "Benz Circle, Vijayawada",
            "budget_inr": 8500000,
            "budget_formatted": "₹85 Lakhs",
            "requirements": "Main road facing shop, ground floor 1200-1500 sqft, bank loan pre-approved",
            "status": "WARM",
            "source": "Wispr Flow Note",
            "language": "Hinglish",
            "created_at": "2026-11-28T09:15:00+05:30",
            "updated_at": "2026-11-28T09:15:00+05:30"
        },
        {
            "lead_id": "LEAD-103",
            "user_id": "broker_1",
            "customer_name": "Lakshmi Narayana",
            "phone": "+91 99890 54321",
            "property_type": "Plot",
            "configuration": "300 sq yds Plot",
            "location": "Tellapur, Hyderabad",
            "budget_inr": 22000000,
            "budget_formatted": "₹2.2 Cr",
            "requirements": "HMDA approved villa plot, clear title, immediate registration",
            "status": "HOT",
            "source": "Voice Assistant",
            "language": "Tenglish",
            "created_at": "2026-11-27T16:00:00+05:30",
            "updated_at": "2026-11-27T16:00:00+05:30"
        },
        {
            "lead_id": "LEAD-104",
            "user_id": "broker_1",
            "customer_name": "Rajesh Verma",
            "phone": "+91 98850 99887",
            "property_type": "Apartment",
            "configuration": "2 BHK",
            "location": "Beach Road, Visakhapatnam",
            "budget_inr": 7500000,
            "budget_formatted": "₹75 Lakhs",
            "requirements": "Sea-facing balcony, ready to move in",
            "status": "CONTACTED",
            "source": "Voice Assistant",
            "language": "English",
            "created_at": "2026-11-26T14:20:00+05:30",
            "updated_at": "2026-11-26T14:20:00+05:30"
        },
        {
            "lead_id": "LEAD-105",
            "user_id": "broker_1",
            "customer_name": "K. Venkatesh",
            "phone": "+91 97000 11223",
            "property_type": "Commercial",
            "configuration": "Commercial Land",
            "location": "Guntur Ring Road",
            "budget_inr": 11000000,
            "budget_formatted": "₹1.1 Cr",
            "requirements": "Corner bit for warehouse/retail setup",
            "status": "NEW",
            "source": "Wispr Flow Note",
            "language": "Tenglish",
            "created_at": "2026-11-25T11:45:00+05:30",
            "updated_at": "2026-11-25T11:45:00+05:30"
        }
    ]

    demo_followups = [
        {
            "followup_id": "FUP-201",
            "user_id": "broker_1",
            "lead_id": "LEAD-101",
            "customer_name": "Srinivas Rao Garu",
            "phone": "+91 98480 12345",
            "scheduled_at": "2026-11-28T16:00:00+05:30",
            "status": "PENDING",
            "notes": "Confirm Sunday 10am Madhapur site visit with family",
            "priority": "high",
            "created_at": "2026-11-28T10:35:00+05:30"
        },
        {
            "followup_id": "FUP-202",
            "user_id": "broker_1",
            "lead_id": "LEAD-102",
            "customer_name": "Amit Patel",
            "phone": "+91 94401 67890",
            "scheduled_at": "2026-11-28T18:30:00+05:30",
            "status": "PENDING",
            "notes": "WhatsApp Benz Circle ground floor layout plan",
            "priority": "medium",
            "created_at": "2026-11-28T09:20:00+05:30"
        },
        {
            "followup_id": "FUP-203",
            "user_id": "broker_1",
            "lead_id": "LEAD-103",
            "customer_name": "Lakshmi Narayana",
            "phone": "+91 99890 54321",
            "scheduled_at": "2026-11-29T11:00:00+05:30",
            "status": "PENDING",
            "notes": "Share HMDA layout copy and survey numbers for Tellapur plot",
            "priority": "medium",
            "created_at": "2026-11-27T16:10:00+05:30"
        }
    ]

    demo_activities = [
        {
            "activity_id": "ACT-301",
            "user_id": "broker_1",
            "lead_id": "LEAD-101",
            "customer_name": "Srinivas Rao Garu",
            "intent": "CREATE_LEAD",
            "action": "Created 3BHK Lead in Madhapur (₹1.35 Cr)",
            "result": "SUCCESS",
            "transcript": "Ramesh Garu phone chesaaru, Madhapur lo 3BHK flat kavali, budget 1.35 Cr...",
            "created_at": "2026-11-28T10:30:00+05:30"
        },
        {
            "activity_id": "ACT-302",
            "user_id": "broker_1",
            "lead_id": "LEAD-101",
            "customer_name": "Srinivas Rao Garu",
            "intent": "SCHEDULE_FOLLOWUP",
            "action": "Scheduled Site Visit Confirmation Call",
            "result": "SUCCESS",
            "transcript": "Sunday site visit arrange cheyali, Saturday evening call cheyyali",
            "created_at": "2026-11-28T10:35:00+05:30"
        }
    ]

    # Save to MongoDB if connected
    leads_col = get_leads_collection()
    followups_col = get_followups_collection()
    activities_col = get_activities_collection()

    if leads_col is not None and leads_col.count_documents({}) == 0:
        leads_col.insert_many([dict(d) for d in demo_leads])
        logger.info("Seeded %d leads into MongoDB Atlas", len(demo_leads))

    if followups_col is not None and followups_col.count_documents({}) == 0:
        followups_col.insert_many([dict(d) for d in demo_followups])
        logger.info("Seeded %d follow-ups into MongoDB Atlas", len(demo_followups))

    if activities_col is not None and activities_col.count_documents({}) == 0:
        activities_col.insert_many([dict(d) for d in demo_activities])
        logger.info("Seeded %d activities into MongoDB Atlas", len(demo_activities))

    # Also prime in-memory fallback
    if not _in_memory_leads:
        for lead in demo_leads:
            _in_memory_leads[lead["lead_id"]] = dict(lead)
    if not _in_memory_followups:
        for fup in demo_followups:
            _in_memory_followups[fup["followup_id"]] = dict(fup)
    if not _in_memory_activities:
        _in_memory_activities.extend([dict(a) for a in demo_activities])
