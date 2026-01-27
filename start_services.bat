@echo off
REM Start Docker compose services (db + web)
pushd %~dp0
echo Starting services (docker compose up -d)...
docker compose -f "%~dp0docker-compose.yml" up -d
if %ERRORLEVEL% neq 0 echo Docker compose returned error %ERRORLEVEL%
popd
