@echo off
REM run_server.bat - start the FastAPI server using Uvicorn from root directory
setlocal

if not defined DATABASE_URL (
  if exist .env (
    for /f "usebackq tokens=1,2 delims==" %%a in ('.env') do (
      if /i "%%a"=="DATABASE_URL" set DATABASE_URL=%%b
    )
  )
)

if not defined DATABASE_URL (
  echo DATABASE_URL not set. Using default example from .env.example
  set DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
)

echo Using DATABASE_URL=%DATABASE_URL%

echo Starting server with auto-reload...
python -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload

endlocal
