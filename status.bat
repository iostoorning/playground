@echo off
REM Show docker-compose status for the project
pushd %~dp0
echo Docker compose ps:
docker compose -f "%~dp0docker-compose.yml" ps
echo
echo Docker containers (docker ps -a):
docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"
popd
