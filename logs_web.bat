@echo off
REM Stream web service logs
pushd %~dp0
echo Streaming web logs (CTRL+C to stop)...
docker compose -f "%~dp0docker-compose.yml" logs -f web
popd
