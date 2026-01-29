"""
Backend server for the Zalupa API application.

This module implements a FastAPI-based REST API for managing drivers, customers, tours, offers, and active tours.
It includes authentication, admin endpoints, and serves static frontend files.

Key features:
- User registration and login for drivers and customers
- CRUD operations for drivers, customers, tours, and offers
- Booking system for offers leading to active tours
- Admin panel for database management and status monitoring
- CORS support for frontend integration
- Static file serving for the web interface
"""

import os  # For environment variables and file path operations
import asyncio  # For asynchronous operations (though not heavily used here)
import hashlib  # For password hashing
import uuid  # For generating unique tokens and salts
import time  # For uptime calculation
import datetime  # For time parsing and handling
import mimetypes  # For MIME type registration for static files
from typing import Optional  # Type hints for optional parameters
from decimal import Decimal  # For precise decimal handling (e.g., prices)

import asyncpg  # PostgreSQL async driver
from fastapi import FastAPI, HTTPException, Form, Header, Request, Depends  # FastAPI core components
from fastapi.middleware.cors import CORSMiddleware  # CORS middleware for cross-origin requests
from fastapi.staticfiles import StaticFiles  # For serving static files
from pydantic import BaseModel, Field, ValidationError  # For data validation and serialization

# Database configuration
# Retrieve DATABASE_URL from environment variables, default to local PostgreSQL if not set
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/postgres"

# Initialize FastAPI application with title
app = FastAPI(title="Zalupe API")

# Record server start time for uptime calculations in admin status
START_TIME = time.time()

# Add CORS middleware to allow cross-origin requests from any origin
# This is necessary for the frontend to communicate with the backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow requests from any origin
    allow_credentials=True,  # Allow credentials (cookies, authorization headers)
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

# Serve frontend static files
# First, try to find frontend directory relative to this script (for development)
# If not found, fall back to /app/frontend (for containerized deployment)
frontend_dir = os.path.join(os.path.dirname(__file__), 'frontend')
frontend_dir = os.path.normpath(frontend_dir)
if os.path.isdir(frontend_dir):
    # Register MIME types for common frontend files to ensure proper serving
    # Some Docker images may have incomplete MIME type databases
    mimetypes.add_type('text/css', '.css')
    mimetypes.add_type('application/javascript', '.js')
    mimetypes.add_type('application/javascript', '.mjs')
    # Mount the static directory to serve frontend files
    app.mount("/static", StaticFiles(directory=os.path.join(frontend_dir, 'static')), name="static")
else:
    # Fallback for containerized environment
    if os.path.isdir('/app/frontend'):
        mimetypes.add_type('text/css', '.css')
        mimetypes.add_type('application/javascript', '.js')
        mimetypes.add_type('application/javascript', '.mjs')
        app.mount("/static", StaticFiles(directory='/app/frontend/static'), name="static")


# Pydantic models for API request/response validation and serialization

# Model for creating a new driver (input data)
class DriverCreate(BaseModel):
    auto_info: Optional[int] = None  # Optional vehicle information (ID or code)
    username: Optional[int] = Field(None, description="numeric username field (DB is bigint)")  # Driver's numeric username
    age: Optional[int] = None  # Driver's age
    exp: Optional[int] = None  # Years of driving experience
    rating: Optional[float] = None  # Driver's rating (e.g., 4.5)
    location: Optional[str] = None  # Driver's location or operating area


# Model for driver response (includes database-generated fields)
class DriverOut(DriverCreate):
    driver_id: int  # Auto-generated unique driver identifier
    created_at: Optional[str] = None  # Timestamp when driver was created
    updated_at: Optional[str] = None  # Timestamp when driver was last updated


# Model for creating a new customer (input data)
class CustomerCreate(BaseModel):
    phone_number: str  # Customer's phone number (used as identifier)
    username: str  # Customer's display name


# Model for customer response (includes database-generated fields)
class CustomerOut(CustomerCreate):
    customer_id: int  # Auto-generated unique customer identifier
    created_at: Optional[str] = None  # Timestamp when customer was created
    updated_at: Optional[str] = None  # Timestamp when customer was last updated


# Model for creating an active tour (input data)
class ActiveTourCreate(BaseModel):
    tour_id: int  # ID of the tour being booked
    driver_id: int  # ID of the driver providing the service
    customer_id: int  # ID of the customer booking the tour
    meeting_time: str  # Time when driver and customer will meet
    meeting_place: str  # Location where driver and customer will meet
    price: Decimal  # Agreed price for the tour


# Authentication models for proper validation error handling

class RegisterRequest(BaseModel):
    user_type: str  # Must be 'driver' or 'customer'
    username: str  # Required for both driver and customer
    password: str  # Required password
    phone_number: Optional[str] = None  # Required for customer, optional for driver


class LoginRequest(BaseModel):
    user_type: str  # Must be 'driver' or 'customer'
    identifier: str  # Username/ID for driver, phone/username for customer
    password: str  # Required password


# Global database connection pool
# Initialized on startup and closed on shutdown
pool: Optional[asyncpg.pool.Pool] = None


# Database table creation functions
# These functions ensure required tables exist on application startup

async def ensure_auth_tables(conn: asyncpg.Connection):
    """
    Create authentication-related tables if they don't exist.
    Includes Auth table for storing user credentials, Tokens table for session management,
    and Offers table for driver tour offerings.
    """
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS "Auth" (
            "auth_id" serial PRIMARY KEY,
            "user_type" varchar(16) NOT NULL,
            "user_ref_id" bigint NOT NULL,
            "password_hash" varchar(128) NOT NULL,
            "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS "Tokens" (
            "token" varchar(64) PRIMARY KEY,
            "user_type" varchar(16) NOT NULL,
            "user_ref_id" bigint NOT NULL,
            "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
        );
        -- Offers table: drivers post offers for tours (available for booking)
        CREATE TABLE IF NOT EXISTS "Offers" (
            "offer_id" serial PRIMARY KEY,
            "tour_id" bigint NOT NULL,
            "driver_id" bigint NOT NULL,
            "meeting_time" time without time zone NOT NULL,
            "meeting_place" varchar(200) NOT NULL,
            "price" numeric(10,2) NOT NULL,
            "seats" smallint DEFAULT 1,
            "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
            "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT "Offers_fk1" FOREIGN KEY ("tour_id") REFERENCES "Tours"("tour_id"),
            CONSTRAINT "Offers_fk2" FOREIGN KEY ("driver_id") REFERENCES "Drivers"("driver_id")
        );
        """
    )


async def ensure_app_tables(conn: asyncpg.Connection):
    """
    Create main application tables if they don't exist.
    Currently creates the Tours table for storing tour information.
    """
    # create Tours if not exists (in case init.sql wasn't used)
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS "Tours" (
            "tour_id" serial PRIMARY KEY,
            "name" varchar(100),
            "path_distance" integer,
            "description" varchar(255),
            "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
            "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
        );
        """
    )


# Application lifecycle event handlers

@app.on_event("startup")
async def startup():
    """
    Initialize database connection pool and ensure tables exist on application startup.
    """
    global pool
    pool = await asyncpg.create_pool(DATABASE_URL)
    async with pool.acquire() as conn:
        await ensure_auth_tables(conn)
        await ensure_app_tables(conn)


@app.on_event("shutdown")
async def shutdown():
    """
    Close database connection pool on application shutdown.
    """
    global pool
    if pool:
        await pool.close()


# Password hashing utilities

def hash_password(password: str, salt: Optional[str] = None) -> str:
    """
    Hash a password using SHA-256 with a salt for secure storage.

    Args:
        password: The plain text password to hash
        salt: Optional salt string; if not provided, a random UUID hex is generated

    Returns:
        String in format "salt$hash" for storage
    """
    if salt is None:
        salt = uuid.uuid4().hex
    h = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    return f"{salt}${h}"


def verify_password(stored: str, password: str) -> bool:
    """
    Verify a password against a stored hash.

    Args:
        stored: The stored hash string in "salt$hash" format
        password: The plain text password to verify

    Returns:
        True if password matches, False otherwise
    """
    try:
        salt, h = stored.split('$', 1)
    except Exception:
        return False
    return hashlib.sha256((salt + password).encode('utf-8')).hexdigest() == h


# Driver and Customer CRUD endpoints

@app.post("/drivers", response_model=DriverOut)
async def create_driver(d: DriverCreate):
    """
    Create a new driver record.

    Accepts driver information and stores it in the database.
    Returns the created driver with generated ID and timestamps.
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            'INSERT INTO "Drivers" ("auto_info","username","age","exp","rating","location") VALUES ($1,$2,$3,$4,$5,$6) RETURNING "driver_id","created_at","updated_at"',
            d.auto_info, d.username, d.age, d.exp, d.rating, d.location,
        )
        if not row:
            raise HTTPException(status_code=500, detail="Failed to create driver")
        return DriverOut(driver_id=row["driver_id"], created_at=str(row["created_at"]), updated_at=str(row["updated_at"]), **d.dict())


@app.get("/drivers/{driver_id}", response_model=DriverOut)
async def get_driver(driver_id: int):
    """
    Retrieve a driver by their ID.

    Args:
        driver_id: The unique identifier of the driver

    Returns:
        Driver information including all stored fields

    Raises:
        HTTPException: 404 if driver not found
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM "Drivers" WHERE "driver_id"=$1', driver_id)
        if not row:
            raise HTTPException(status_code=404, detail="Driver not found")
        data = {k: row[k] for k in row.keys()}
        return DriverOut(driver_id=data.pop("driver_id"), created_at=str(data.get("created_at")), updated_at=str(data.get("updated_at")), **data)


@app.post("/customers", response_model=CustomerOut)
async def create_customer(c: CustomerCreate):
    """
    Create a new customer record.

    Handles phone number normalization and duplicate phone number scenarios.
    If a customer with the same phone number already exists, returns the existing record.

    Args:
        c: Customer creation data including phone number and username

    Returns:
        Created or existing customer information
    """
    async with pool.acquire() as conn:
        # Normalize phone number to digits-only for database storage
        phone_digits = ''.join(ch for ch in c.phone_number if ch.isdigit()) if c.phone_number else ''
        if phone_digits:
            phone_param = int(phone_digits)
        else:
            phone_param = c.phone_number

        try:
            row = await conn.fetchrow(
                'INSERT INTO "Customers" ("phone_number","username") VALUES ($1,$2) RETURNING "customer_id","created_at","updated_at"',
                phone_param,
                c.username,
            )
        except asyncpg.exceptions.UniqueViolationError:
            # If phone number already exists, fetch the existing record instead of failing
            row = await conn.fetchrow('SELECT "customer_id","created_at","updated_at","phone_number","username" FROM "Customers" WHERE "phone_number"=$1', phone_param)
        if not row:
            raise HTTPException(status_code=500, detail="Failed to create customer")
        # Ensure phone_number and username are strings for the response
        resp_phone = str(row.get("phone_number")) if row.get("phone_number") is not None else c.phone_number
        resp_username = row.get("username") if row.get("username") is not None else c.username
        return CustomerOut(customer_id=row["customer_id"], created_at=str(row["created_at"]), updated_at=str(row["updated_at"]), phone_number=resp_phone, username=resp_username)


@app.post("/active_tours")
async def create_active_tour(at: ActiveTourCreate):
    """
    Create a new active tour record.

    This endpoint allows direct creation of active tours, typically used for
    administrative purposes or when booking details are already known.

    Args:
        at: Active tour creation data including tour, driver, customer IDs and meeting details

    Returns:
        Success status
    """
    async with pool.acquire() as conn:
        await conn.execute(
            'INSERT INTO "ActiveTour" ("tour_id","driver_id","customer_id","meeting_time","meeting_place","price") VALUES ($1,$2,$3,$4,$5,$6)',
            at.tour_id, at.driver_id, at.customer_id, at.meeting_time, at.meeting_place, at.price,
        )
        return {"status": "ok"}


@app.post("/auth/register", response_model=dict)
async def auth_register(
    user_type: str = Form(...),
    username: str = Form(...),
    password: str = Form(...),
    phone_number: Optional[str] = Form(None)
):
    """
    Register either a driver or a customer.

    For drivers: provide user_type=driver, username (numeric), password and optional other fields via API `/drivers`.
    For customers: provide user_type=customer, phone_number and username and password.
    """
    # Validate required fields manually and return field-specific errors
    errors = []

    if not user_type:
        errors.append({"type": "missing", "loc": ["body", "user_type"], "msg": "Field required", "input": user_type})
    elif user_type not in ("driver", "customer"):
        errors.append({"type": "value_error", "loc": ["body", "user_type"], "msg": "user_type must be 'driver' or 'customer'", "input": user_type})

    if not username:
        errors.append({"type": "missing", "loc": ["body", "username"], "msg": "Field required", "input": username})

    if not password:
        errors.append({"type": "missing", "loc": ["body", "password"], "msg": "Field required", "input": password})

    if user_type == "customer" and not phone_number:
        errors.append({"type": "missing", "loc": ["body", "phone_number"], "msg": "Field required", "input": phone_number})

    # If there are validation errors, return them in FastAPI format
    if errors:
        raise HTTPException(status_code=422, detail=errors)

    async with pool.acquire() as conn:
        if user_type == 'driver':
            # try to create driver record (username should be numeric as per init.sql)
            try:
                username_val = int(username)
            except Exception:
                raise HTTPException(status_code=400, detail=[{"type": "value_error", "loc": ["body", "username"], "msg": "Driver username must be numeric", "input": username}])
            row = await conn.fetchrow('INSERT INTO "Drivers" ("username") VALUES ($1) RETURNING "driver_id"', username_val)
            user_ref_id = row['driver_id']
        else:
            if not phone_number:
                raise HTTPException(status_code=400, detail=[{"type": "missing", "loc": ["body", "phone_number"], "msg": "phone_number required for customer", "input": phone_number}])
            # create customer
            try:
                phone_val = int(phone_number) if phone_number.isdigit() else int(phone_number.replace("+","")) if phone_number.replace("+","").isdigit() else phone_number
                row = await conn.fetchrow('INSERT INTO "Customers" ("phone_number","username") VALUES ($1,$2) RETURNING "customer_id"', phone_val, username)
            except Exception:
                row = await conn.fetchrow('INSERT INTO "Customers" ("phone_number","username") VALUES ($1,$2) RETURNING "customer_id"', phone_number, username)
            user_ref_id = row['customer_id']

        # store password hash in Auth table
        ph = hash_password(password)
        await conn.execute('INSERT INTO "Auth" ("user_type","user_ref_id","password_hash") VALUES ($1,$2,$3)', user_type, user_ref_id, ph)
        # generate token and persist so user is auto-authenticated after registration
        token = uuid.uuid4().hex
        await conn.execute('INSERT INTO "Tokens" ("token","user_type","user_ref_id") VALUES ($1,$2,$3)', token, user_type, user_ref_id)
        return {"status": "ok", "user_type": user_type, "user_ref_id": user_ref_id, "access_token": token, "token_type": "bearer"}


@app.post("/auth/login")
async def auth_login(user_type: str = Form(...), identifier: str = Form(...), password: str = Form(...)):
    """Login by user_type and identifier.
    For drivers: identifier is numeric driver_id or username (if numeric).
    For customers: identifier is customer_id or phone_number.
    """
    # Validate input parameters first
    if not user_type or user_type not in ("driver", "customer"):
        raise HTTPException(status_code=400, detail=[{"type": "value_error", "loc": ["body", "user_type"], "msg": "user_type must be 'driver' or 'customer'", "input": user_type}])

    if not identifier:
        raise HTTPException(status_code=400, detail=[{"type": "missing", "loc": ["body", "identifier"], "msg": "Идентификатор обязателен", "input": identifier}])

    if not password:
        raise HTTPException(status_code=400, detail=[{"type": "missing", "loc": ["body", "password"], "msg": "Пароль обязателен", "input": password}])

    # Check if database pool is available
    if pool is None:
        raise HTTPException(status_code=500, detail=[{"type": "server_error", "loc": ["server"], "msg": "База данных недоступна", "input": None}])

    try:
        async with pool.acquire() as conn:
            # try to find referenced auth row
            if user_type == 'driver':
                # identifier may be driver_id OR numeric username
                auth_row = None
                try:
                    ident = int(identifier)
                except Exception:
                    raise HTTPException(status_code=400, detail=[{"type": "value_error", "loc": ["body", "identifier"], "msg": "Неверный формат идентификатора", "input": identifier}])

                # 1) Try as driver_id
                auth_row = await conn.fetchrow('SELECT a.* FROM "Auth" a WHERE a."user_type"=$1 AND a."user_ref_id"=$2', 'driver', ident)

                # 2) If not found, treat as username
                if not auth_row:
                    row = await conn.fetchrow('SELECT "driver_id" FROM "Drivers" WHERE "username"=$1', ident)
                    if row:
                        auth_row = await conn.fetchrow('SELECT * FROM "Auth" WHERE "user_type"=$1 AND "user_ref_id"=$2', 'driver', row['driver_id'])
            elif user_type == 'customer':
                auth_row = None
                ident_int = None
                try:
                    ident_int = int(identifier)
                except Exception:
                    ident_int = None

                # 1) Try as customer_id when numeric
                if ident_int is not None:
                    auth_row = await conn.fetchrow('SELECT * FROM "Auth" WHERE "user_type"=$1 AND "user_ref_id"=$2', 'customer', ident_int)

                # 2) If not found, treat as phone_number (supports both numeric and string storage)
                if not auth_row:
                    row = None
                    if ident_int is not None:
                        row = await conn.fetchrow('SELECT "customer_id" FROM "Customers" WHERE "phone_number"=$1', ident_int)
                    if not row:
                        row = await conn.fetchrow('SELECT "customer_id" FROM "Customers" WHERE "phone_number"=$1', identifier)
                    if not row:
                        raise HTTPException(status_code=401, detail=[{"type": "value_error", "loc": ["body", "identifier"], "msg": "Неверный идентификатор (ID или телефон/имя)", "input": identifier}])
                    auth_row = await conn.fetchrow('SELECT * FROM "Auth" WHERE "user_type"=$1 AND "user_ref_id"=$2', 'customer', row['customer_id'])

            if not auth_row:
                raise HTTPException(status_code=401, detail=[{"type": "value_error", "loc": ["body", "identifier"], "msg": "Неверный идентификатор (ID или телефон/имя)", "input": identifier}])
            if not verify_password(auth_row['password_hash'], password):
                raise HTTPException(status_code=401, detail=[{"type": "value_error", "loc": ["body", "password"], "msg": "Неверный пароль", "input": password}])

            # generate token and persist
            token = uuid.uuid4().hex
            await conn.execute('INSERT INTO "Tokens" ("token","user_type","user_ref_id") VALUES ($1,$2,$3)', token, auth_row['user_type'], auth_row['user_ref_id'])
            return {"access_token": token, "token_type": "bearer"}
    except HTTPException:
        # Re-raise HTTPExceptions as they are already properly formatted
        raise
    except Exception as e:
        # Catch any unexpected errors and return proper JSON response
        raise HTTPException(status_code=500, detail=[{"type": "server_error", "loc": ["server"], "msg": "Внутренняя ошибка сервера", "input": None}])


# Utility endpoints and helper functions

@app.get("/frontend")
async def serve_frontend():
    """
    Provide instructions for accessing the frontend interface.

    This endpoint serves as a simple redirect/guide to the static frontend files.
    """
    return {"message": "Open /static/index.html in your browser"}


@app.get('/me')
async def get_me(authorization: Optional[str] = Header(None, alias="Authorization")):
    """
    Get current user information from access token.

    Extracts user type and reference ID from the provided bearer token.

    Args:
        authorization: Bearer token in Authorization header

    Returns:
        User type and reference ID

    Raises:
        HTTPException: 401 for missing or invalid token
    """
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Missing token")
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT "user_type","user_ref_id" FROM "Tokens" WHERE "token"=$1', token)
        if not row:
            raise HTTPException(status_code=401, detail="Invalid token")
        return {"user_type": row['user_type'], "user_ref_id": row['user_ref_id']}


def _extract_bearer(header: Optional[str]) -> Optional[str]:
    """
    Extract bearer token from Authorization header.

    Handles various formats and normalizes the token string.

    Args:
        header: Raw Authorization header value

    Returns:
        Extracted token string or None
    """
    if not header:
        return None
    if header.lower().startswith("bearer "):
        return header.split(" ", 1)[1].strip()
    return header.strip()


async def _require_admin_token(authorization: Optional[str] = Header(None, alias="Authorization")):
    """
    Dependency function to require valid admin token.

    Validates that the provided token belongs to an admin user.
    Used as a FastAPI dependency for admin-only endpoints.

    Args:
        authorization: Bearer token in Authorization header

    Returns:
        Token string if valid

    Raises:
        HTTPException: 401 for missing token, 403 for invalid admin token
    """
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Missing admin token")
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT token FROM "Tokens" WHERE "token"=$1 AND "user_type"=$2', token, 'admin')
        if not row:
            raise HTTPException(status_code=403, detail="Invalid admin token")
    return token


@app.post('/admin/login')
async def admin_login(username: str = Form(...), password: str = Form(...)):
    admin_user = os.getenv('ADMIN_USER', 'admin')
    admin_pass = os.getenv('ADMIN_PASSWORD', 'admin')
    if username != admin_user or password != admin_pass:
        raise HTTPException(status_code=401, detail='Invalid admin credentials')
    token = uuid.uuid4().hex
    async with pool.acquire() as conn:
        await conn.execute('INSERT INTO "Tokens" ("token","user_type","user_ref_id") VALUES ($1,$2,$3)', token, 'admin', 0)
    return {"access_token": token, "token_type": "bearer"}


@app.get('/admin/status')
async def admin_status(_token: str = Depends(_require_admin_token)):
    async with pool.acquire() as conn:
        try:
            drivers = await conn.fetchval('SELECT COUNT(*) FROM "Drivers"')
        except Exception:
            drivers = None
        try:
            customers = await conn.fetchval('SELECT COUNT(*) FROM "Customers"')
        except Exception:
            customers = None
        try:
            active = await conn.fetchval('SELECT COUNT(*) FROM "ActiveTour"')
        except Exception:
            active = None
        tokens = await conn.fetchval('SELECT COUNT(*) FROM "Tokens"')
    uptime = int(time.time() - START_TIME)
    return {"uptime_seconds": uptime, "drivers": drivers, "customers": customers, "active_tours": active, "tokens": tokens}


@app.get('/admin/db/tables')
async def admin_db_tables(_token: str = Depends(_require_admin_token)):
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT tablename FROM pg_tables WHERE schemaname='public'")
    return [r['tablename'] for r in rows]


@app.get('/admin/db/{table_name}')
async def admin_db_table(table_name: str, limit: int = 100, _token: str = Depends(_require_admin_token)):
    # simple fetch of table rows (no SQL injection protection — admin only)
    async with pool.acquire() as conn:
        try:
            rows = await conn.fetch(f'SELECT * FROM "{table_name}" LIMIT $1', limit)
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))
    result = [dict(row) for row in rows]
    return {"rows": result}


@app.post('/admin/query')
async def admin_query(payload: dict, _token: str = Depends(_require_admin_token)):
    sql = payload.get('sql')
    if not sql:
        raise HTTPException(status_code=400, detail='sql required')
    async with pool.acquire() as conn:
        try:
            if sql.strip().lower().startswith('select'):
                rows = await conn.fetch(sql)
                return {"rows": [dict(r) for r in rows]}
            else:
                res = await conn.execute(sql)
                return {"result": res}
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


# Admin: create a Tour (route)
@app.post('/admin/tours')
async def admin_create_tour(name: str = Form(...), path_distance: int = Form(None), description: str = Form(None), _token: str = Depends(_require_admin_token)):
    async with pool.acquire() as conn:
        row = await conn.fetchrow('INSERT INTO "Tours" ("name","path_distance","description") VALUES ($1,$2,$3) RETURNING "tour_id"', name, path_distance, description)
        return {"tour_id": row['tour_id'], "name": name}


@app.get('/tours')
async def list_tours():
    async with pool.acquire() as conn:
        rows = await conn.fetch('SELECT * FROM "Tours" ORDER BY "tour_id"')
    return [dict(r) for r in rows]


# Tour offers and booking system

@app.post('/drivers/{driver_id}/offers')
async def create_offer(driver_id: int, tour_id: int = Form(...), meeting_time: str = Form(...), meeting_place: str = Form(...), price: Decimal = Form(...), seats: int = Form(1)):
    """
    Create a new tour offer by a driver.

    Allows drivers to post offers for specific tours with meeting details and pricing.
    Validates driver existence and parses meeting time in multiple formats.

    Args:
        driver_id: ID of the driver creating the offer
        tour_id: ID of the tour being offered
        meeting_time: Meeting time (ISO format like "14:30" or "14:30:00")
        meeting_place: Location for meeting driver and customer
        price: Offered price for the tour
        seats: Number of available seats (default 1)

    Returns:
        Created offer ID

    Raises:
        HTTPException: 404 if driver not found, 400 for invalid time format
    """
    async with pool.acquire() as conn:
        # Verify driver exists
        d = await conn.fetchrow('SELECT * FROM "Drivers" WHERE "driver_id"=$1', driver_id)
        if not d:
            raise HTTPException(status_code=404, detail='Driver not found')

        # Parse meeting time - support multiple formats for flexibility
        mt = meeting_time
        if isinstance(meeting_time, str):
            try:
                mt = datetime.time.fromisoformat(meeting_time)
            except Exception:
                try:
                    parts = [int(p) for p in meeting_time.split(':')]
                    if len(parts) == 2:
                        mt = datetime.time(parts[0], parts[1])
                    elif len(parts) >= 3:
                        mt = datetime.time(parts[0], parts[1], parts[2])
                    else:
                        raise
                except Exception:
                    raise HTTPException(status_code=400, detail='Invalid meeting_time format')

        row = await conn.fetchrow('INSERT INTO "Offers" ("tour_id","driver_id","meeting_time","meeting_place","price","seats") VALUES ($1,$2,$3,$4,$5,$6) RETURNING "offer_id"', tour_id, driver_id, mt, meeting_place, price, seats)
        return {"offer_id": row['offer_id']}


@app.get('/offers')
async def list_offers(tour_id: Optional[int] = None):
    """
    List available tour offers with detailed information.

    Returns offers joined with tour and driver details for rich display.
    Can filter by specific tour or show all offers.

    Args:
        tour_id: Optional tour ID to filter offers

    Returns:
        List of offers with tour name, driver info, ratings, and locations
    """
    async with pool.acquire() as conn:
        if tour_id:
            rows = await conn.fetch('''
                SELECT o.*, t.name as tour_name, d.username as driver_username, d.rating as driver_rating, d.location as driver_location
                FROM "Offers" o
                JOIN "Tours" t ON t."tour_id"=o."tour_id"
                JOIN "Drivers" d ON d."driver_id"=o."driver_id"
                WHERE o."tour_id"=$1
                ORDER BY o."created_at" DESC
            ''', tour_id)
        else:
            rows = await conn.fetch('''
                SELECT o.*, t.name as tour_name, d.username as driver_username, d.rating as driver_rating, d.location as driver_location
                FROM "Offers" o
                JOIN "Tours" t ON t."tour_id"=o."tour_id"
                JOIN "Drivers" d ON d."driver_id"=o."driver_id"
                ORDER BY o."created_at" DESC
            ''')
    return [dict(r) for r in rows]


@app.post('/offers/{offer_id}/book')
async def book_offer(offer_id: int, customer_id: int = Form(...)):
    """
    Book a tour offer, creating an active tour.

    When a customer books an offer, this creates an ActiveTour record
    linking the customer, driver, and tour with the agreed details.

    Args:
        offer_id: ID of the offer being booked
        customer_id: ID of the customer making the booking

    Returns:
        Created active tour ID

    Raises:
        HTTPException: 404 if offer or customer not found
    """
    async with pool.acquire() as conn:
        offer = await conn.fetchrow('SELECT * FROM "Offers" WHERE "offer_id"=$1', offer_id)
        if not offer:
            raise HTTPException(status_code=404, detail='Offer not found')

        # Verify customer exists
        cust = await conn.fetchrow('SELECT * FROM "Customers" WHERE "customer_id"=$1', customer_id)
        if not cust:
            raise HTTPException(status_code=404, detail='Customer not found')

        # Create ActiveTour using offer details
        row = await conn.fetchrow('INSERT INTO "ActiveTour" ("tour_id","driver_id","customer_id","meeting_time","meeting_place","price") VALUES ($1,$2,$3,$4,$5,$6) RETURNING "active_id"', offer['tour_id'], offer['driver_id'], customer_id, offer['meeting_time'], offer['meeting_place'], offer['price'])
        return {"active_id": row['active_id']}
