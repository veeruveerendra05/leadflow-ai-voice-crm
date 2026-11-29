import os
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any
import secrets
import bcrypt
import jwt
from dotenv import load_dotenv

from database import get_users_collection, is_mongo_connected
from schemas.schemas import UserRegister, UserResponse

load_dotenv()

logger = logging.getLogger("auth_service")

# Cryptographically secure secret handling: Never allow predictable static secrets in production
_RAW_SECRET = os.getenv("JWT_SECRET", "").strip()
_INSECURE_SECRETS = {
    "leadflow_default_secret_key_change_in_production",
    "leadflow_super_secret_docker_compose_jwt_key_2026",
    "secret",
    "changeme"
}

if not _RAW_SECRET or _RAW_SECRET in _INSECURE_SECRETS:
    # Check for persisted runtime secret file to keep user authentication valid across container/backend restarts
    secret_file = os.path.join(os.path.dirname(__file__), "..", ".runtime_jwt_secret")
    loaded_secret = ""
    if os.path.exists(secret_file):
        try:
            with open(secret_file, "r", encoding="utf-8") as sf:
                loaded_secret = sf.read().strip()
        except Exception:
            loaded_secret = ""

    if loaded_secret:
        JWT_SECRET = loaded_secret
    elif os.getenv("TESTING") == "true":
        JWT_SECRET = "leadflow_test_secure_token_4f9a2b8e7c1d3f5a6b0c2e4d6f8a"
    else:
        JWT_SECRET = secrets.token_hex(32)
        try:
            with open(secret_file, "w", encoding="utf-8") as sf:
                sf.write(JWT_SECRET)
        except Exception:
            pass
        logger.info("Initialized and persisted secure runtime JWT secret (256-bit entropy).")
else:
    JWT_SECRET = _RAW_SECRET

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "43200"))  # 30 days default

# In-memory user cache for tests or temporary offline mode
_in_memory_users: Dict[str, Dict[str, Any]] = {}

IST = timezone(timedelta(hours=5, minutes=30))


def _now_iso() -> str:
    return datetime.now(IST).isoformat()


def hash_password(password: str) -> str:
    """Hashes a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifies a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception as e:
        logger.warning("Password verification error: %s", str(e))
        return False


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Generates a signed JWT access token containing user claims."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decodes and validates a signed JWT access token."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("JWT token has expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning("Invalid JWT token: %s", str(e))
        return None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Finds user record by email (case-insensitive)."""
    norm_email = email.strip().lower()
    col = get_users_collection()
    if col is not None and is_mongo_connected():
        try:
            doc = col.find_one({"email": norm_email}, {"_id": 0})
            if doc:
                return doc
        except Exception as e:
            logger.warning("Error fetching user from MongoDB: %s", str(e))

    for u in _in_memory_users.values():
        if u.get("email", "").lower() == norm_email:
            return u
    return None


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    """Finds user record by user_id."""
    col = get_users_collection()
    if col is not None and is_mongo_connected():
        try:
            doc = col.find_one({"user_id": user_id}, {"_id": 0})
            if doc:
                return doc
        except Exception as e:
            logger.warning("Error fetching user from MongoDB: %s", str(e))

    return _in_memory_users.get(user_id)


def register_user(req: UserRegister) -> UserResponse:
    """Registers a new CRM user with unique email and bcrypt hashed password."""
    norm_email = req.email.strip().lower()
    existing = get_user_by_email(norm_email)
    if existing:
        raise ValueError(f"An account with email '{norm_email}' already exists. Please log in.")

    user_id = f"usr_{uuid.uuid4().hex[:12]}"
    now = _now_iso()
    hashed_pw = hash_password(req.password)

    user_doc = {
        "user_id": user_id,
        "email": norm_email,
        "name": req.name.strip(),
        "agency_name": (req.agency_name or "").strip() or None,
        "hashed_password": hashed_pw,
        "created_at": now,
        "updated_at": now,
    }

    col = get_users_collection()
    if col is not None and is_mongo_connected():
        try:
            col.insert_one(dict(user_doc))
        except Exception as e:
            logger.error("Failed to persist user in MongoDB: %s", str(e))
            raise RuntimeError("Database error while creating user account.") from e

    _in_memory_users[user_id] = user_doc

    return UserResponse(
        user_id=user_id,
        email=norm_email,
        name=user_doc["name"],
        agency_name=user_doc["agency_name"],
        created_at=now,
    )


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Verifies credentials and returns user document if valid."""
    user = get_user_by_email(email)
    if not user:
        return None
    if not verify_password(password, user.get("hashed_password", "")):
        return None
    return user
