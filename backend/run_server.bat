@echo off
REM run_server.bat - start the FastAPI server using Uvicorn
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

REM Prefer virtualenv python if available
if exist ".venv\Scripts\python.exe" (
  .\.venv\Scripts\python.exe -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
) else (
  python -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
)

endlocal
