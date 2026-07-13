@echo off

REM Go to the container folder
cd /d "%~dp0\..\.."

set DOCKER=C:\Program Files\Docker\Docker\resources\bin\docker.exe

echo Starting Postgres...
"%DOCKER%" compose --env-file .env -f docker-compose.postgres.yml up -d

echo Starting Langfuse...
"%DOCKER%" compose --env-file .env -f docker-compose.langfuse.yml up -d

echo.
echo Containers started successfully.

"%DOCKER%" ps