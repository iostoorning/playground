import os
import asyncio
from typing import Optional
from decimal import Decimal

import asyncpg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    DATABASE_URL= "postgresql://postgres:postgres@localhost:5432/postgres"

app = FastAPI(title="Zalupe API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
