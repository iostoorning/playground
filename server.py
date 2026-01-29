import os
import asyncio
import hashlib
import uuid
import time
import datetime
import mimetypes
from typing import Optional
from decimal import Decimal

import asyncpg
from fastapi import FastAPI, HTTPException, Form, Header, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL= "postgresql://postgres:postgres@localhost:5432/postgres"

app = FastAPI(title="Zalupe API")

# Record server start time for uptime calculations in admin status
START_TIME = time.time()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

class DriverCreate(BaseModel):
    auto_info: Optional[int] = None
    username: Optional[int] = Field(None, description="numeric username field (DB is bigint)")
    age: Optional[int] = None
    exp: Optional[int] = None
    rating: Optional[float] = None
    location: Optional[str] = None

class DriverOut(DriverCreate):
    driver_id: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class CustomerCreate(BaseModel):
    phone_number: str
    username: str

class CustomerOut(CustomerCreate):
    customer_id: int
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class ActiveTourCreate(BaseModel):
    tour_id: int
    driver_id: int
    customer_id: int
    meeting_time: str
    meeting_place: str
    price: Decimal

pool: Optional[asyncpg.pool.Pool] = None


@app.on_event("startup")
async def startup():
    global pool
    pool = await asyncpg.create_pool(DATABASE_URL)


@app.on_event("shutdown")
async def shutdown():
    global pool
    if pool:
        await pool.close()


@app.post("/drivers", response_model=DriverOut)
async def create_driver(d: DriverCreate):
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
    async with pool.acquire() as conn:
        row = await conn.fetchrow('SELECT * FROM "Drivers" WHERE "driver_id"=$1', driver_id)
        if not row:
            raise HTTPException(status_code=404, detail="Driver not found")
        data = {k: row[k] for k in row.keys()}
        return DriverOut(driver_id=data.pop("driver_id"), created_at=str(data.get("created_at")), updated_at=str(data.get("updated_at")), **data)


@app.post("/customers", response_model=CustomerOut)
async def create_customer(c: CustomerCreate):
    async with pool.acquire() as conn:
        try:
            row = await conn.fetchrow(
                'INSERT INTO "Customers" ("phone_number","username") VALUES ($1,$2) RETURNING "customer_id","created_at","updated_at"',
                int(c.phone_number) if c.phone_number.isdigit() else int(c.phone_number.replace("+","")) if c.phone_number.replace("+","").isdigit() else c.phone_number,
                c.username,
            )
        except Exception:
            # Try inserting phone as text if numeric cast failed
            row = await conn.fetchrow(
                'INSERT INTO "Customers" ("phone_number","username") VALUES ($1,$2) RETURNING "customer_id","created_at","updated_at"',
                c.phone_number, c.username,
            )
        if not row:
            raise HTTPException(status_code=500, detail="Failed to create customer")
        return CustomerOut(customer_id=row["customer_id"], created_at=str(row["created_at"]), updated_at=str(row["updated_at"]), **c.dict())


@app.post("/active_tours")
async def create_active_tour(at: ActiveTourCreate):
    async with pool.acquire() as conn:
        row = await conn.execute(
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


@app.get("/frontend")
async def serve_frontend():
    """
    Provide instructions for accessing the frontend interface.

    This endpoint serves as a simple redirect/guide to the static frontend files.
    """
    return {"message": "Open /static/index.html in your browser"}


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
