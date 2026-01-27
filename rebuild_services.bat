@echo off
REM Rebuild and recreate Docker compose services
pushd %~dp0
echo Rebuilding services (docker compose up --build --force-recreate -d)...
docker compose -f "%~dp0docker-compose.yml" up --build --force-recreate -d
if %ERRORLEVEL% neq 0 echo Docker compose returned error %ERRORLEVEL%
popd
