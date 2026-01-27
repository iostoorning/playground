@echo off
REM Attempt to stop local uvicorn/python server started via start_local_server.bat
echo Attempting to stop local Python/uvicorn processes (may affect other Python tasks).
tasklist /FI "IMAGENAME eq python.exe" /FO LIST >nul 2>&1
if %ERRORLEVEL% equ 0 (
  echo Killing python.exe processes...
  taskkill /IM python.exe /F || echo Failed to kill python processes
) else (
  echo No python.exe processes found
)
