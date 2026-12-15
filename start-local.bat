@echo off
setlocal EnableExtensions
title CRBS Local - MySQL + frontend 8081
set "ROOT=%~dp0"
cd /d "%ROOT%"

rem =====================================================================
rem  CRBS competition edition - local dev mode (MySQL + backend 8080 + frontend 8081)
rem  Usage: start-local.bat
rem  Prereq: copy .env.example to .env and fill DB_PASSWORD + APP_TOKEN_SECRET;
rem          local MySQL 8 is running (default localhost:3306; campus_booking is REBUILT).
rem  Behavior:
rem    1) runs scripts\db_init.ps1 (sql/01_schema.sql + sql/02_seed.sql -> baseline 6/5/8/8)
rem    2) opens two windows: backend on 8080 (MySQL profile) and static frontend on 8081
rem    3) opens http://localhost:8081/index.html
rem  No MySQL? Use start-demo.bat (H2 demo mode, zero prerequisites) instead.
rem  NOTE: ASCII-only on purpose; Chinese docs in README.md / deploy\.
rem =====================================================================

if exist ".env" (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
    if not "%%~A"=="" if not defined %%~A set "%%~A=%%~B"
  )
)

if not defined DB_PASSWORD (
  echo [ERROR] DB_PASSWORD is not set.
  echo         Copy .env.example to .env and fill DB_PASSWORD / APP_TOKEN_SECRET.
  echo         No MySQL? Use start-demo.bat ^(H2 demo mode, no MySQL required^).
  exit /b 1
)
if not defined APP_TOKEN_SECRET (
  echo [ERROR] APP_TOKEN_SECRET is not set.
  echo         Copy .env.example to .env and fill it ^(e.g. openssl rand -hex 32^).
  exit /b 1
)
if not defined SPRING_PROFILES_ACTIVE set "SPRING_PROFILES_ACTIVE=mysql"

echo [1/4] Initializing MySQL database ^(sql/01_schema.sql + sql/02_seed.sql^)...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\db_init.ps1"
if errorlevel 1 (
  echo [ERROR] db_init failed. Check MySQL is running and DB_PASSWORD is correct.
  exit /b 1
)

echo [2/4] Starting backend on http://localhost:8080 ^(MySQL profile^)...
start "CRBS-Backend-8080" cmd /k powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\run_backend.ps1"

echo [3/4] Starting static frontend on http://localhost:8081...
start "CRBS-Frontend-8081" cmd /k powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\serve_frontend.ps1"

echo [4/4] Waiting for backend ^(about 10-20s; first Maven run may take longer^)...
timeout /t 12 /nobreak >nul
if not defined CRBS_NO_BROWSER start "" "http://localhost:8081/index.html"

echo.
echo   Frontend : http://localhost:8081/index.html
echo   API      : http://localhost:8080/api/stats
echo   Accounts : admin / 123456 (admin)   student01~student05 / 123456 (student)
echo   Stop     : close the two new windows, or run stop.bat
echo.
exit /b 0
