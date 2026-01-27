# Zalupe Minimal Backend

This folder contains a minimal FastAPI backend that exposes endpoints to create drivers, customers and active tours, and stores data in the PostgreSQL schema defined by `init.sql`.

Files:
- `server.py` — FastAPI application (uses `asyncpg` connection pool).
- `requirements.txt` — Python dependencies.
- `.env.example` — example environment variables.
- `run_server.bat` — Windows helper to run the server with Uvicorn.

Quick start (Windows):

1. Create a Python virtual environment and install deps:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Configure `DATABASE_URL` (copy `.env.example` to `.env` and edit), or set environment variable.

3. Run the server:

```powershell
.\run_server.bat
```

Endpoints:
- `POST /drivers` — create driver (fields: `auto_info`, `username` (numeric), `age`, `exp`, `rating`, `location`).
- `GET /drivers/{id}` — fetch driver by id.
- `POST /customers` — create customer (fields: `phone_number`, `username`).
- `POST /active_tours` — create active tour (fields: `tour_id`, `driver_id`, `customer_id`, `meeting_time`, `meeting_place`, `price`).

Notes:
- The provided DB schema has `"username"` for `Drivers` as `bigint` — the API expects a numeric value for that field.
- Adjust types or DB schema if you prefer textual usernames for drivers.
