@echo off

REM Go to the container folder
cd /d "%~dp0\..\.."

REM Docker executable
set DOCKER=C:\Program Files\Docker\Docker\resources\bin\docker.exe

echo ======================================
echo Stopping Langfuse...
echo ======================================
"%DOCKER%" compose --env-file .env -f docker-compose.langfuse.yml down

echo.
echo ======================================
echo Stopping Postgres...
echo ======================================
"%DOCKER%" compose --env-file .env -f docker-compose.postgres.yml down

echo.
echo ======================================
echo All containers have been stopped.
echo ======================================
