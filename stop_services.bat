@echo off
REM Stop Docker compose services (db + web)
pushd %~dp0
echo Stopping services (docker compose down)...
docker compose -f "%~dp0docker-compose.yml" down
if %ERRORLEVEL% neq 0 echo Docker compose returned error %ERRORLEVEL%
popd
