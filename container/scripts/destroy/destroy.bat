@echo off

REM Go to the container folder
cd /d "%~dp0\..\.."

REM Docker executable
set DOCKER=C:\Program Files\Docker\Docker\resources\bin\docker.exe

echo ======================================
echo Destroying Langfuse stack...
echo ======================================
"%DOCKER%" compose --env-file .env -f docker-compose.langfuse.yml down -v --remove-orphans

echo.
echo ======================================
echo Destroying Postgres stack...
echo ======================================
"%DOCKER%" compose --env-file .env -f docker-compose.postgres.yml down -v --remove-orphans

echo.
echo ======================================
echo Removing unused Docker resources...
echo ======================================
"%DOCKER%" system prune -f

echo.
echo ======================================
echo All stacks have been destroyed.
echo ======================================

