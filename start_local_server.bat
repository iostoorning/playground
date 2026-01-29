@echo off
REM Start the backend server locally (uses backend\.venv if present)
pushd %~dp0\backend
if exist .venv\Scripts\python.exe (
  echo Using virtualenv python
  .venv\Scripts\python.exe -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
) else (
  echo No virtualenv found; using system python
  python -m uvicorn server:app --host 0.0.0.0 --port 8000 --reload
)
popd
