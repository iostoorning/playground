@echo off
REM Stream db service logs
pushd %~dp0
echo Streaming db logs (CTRL+C to stop)...
docker compose -f "%~dp0docker-compose.yml" logs -f db
popd
