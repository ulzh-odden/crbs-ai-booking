@echo off
setlocal EnableExtensions
title CRBS Reset Demo Data
set "ROOT=%~dp0"
cd /d "%ROOT%"

rem =====================================================================
rem  CRBS competition edition - reset demo data (delete data\ H2 database)
rem  Usage: reset-demo.bat [port]   default: stop a demo instance on port 8080 first
rem  Note: start-demo.bat already wipes data\ on every start; this script is for
rem        direct "java -jar ... --spring.profiles.active=demo" users and for
rem        clearing data before/after a demo.
rem  NOTE: ASCII-only on purpose (works on any Windows code page).
rem =====================================================================
set "DEMO_PORT=%~1"
if not defined DEMO_PORT set "DEMO_PORT=8080"
echo [1/2] Stopping CRBS process on port %DEMO_PORT% ^(if running^)...
call "%~dp0stop.bat" %DEMO_PORT% >nul 2>nul
echo [2/2] Removing demo data directory data\ ...
if not exist "data" (
  echo [OK] data\ does not exist, nothing to clean.
  goto :done
)
set "TRIES=0"
:retry
set /a TRIES+=1
rmdir /s /q "data" >nul 2>&1
if not exist "data" (
  echo [OK] data\ removed.
  goto :done
)
if %TRIES% GEQ 6 (
  echo [WARN] data\ could not be fully removed ^(still in use^).
  echo        Stop the demo first ^(Ctrl+C in its window / stop.bat %DEMO_PORT%^), then delete data\ manually.
  exit /b 1
)
timeout /t 1 /nobreak >nul
goto :retry

:done
echo Next start-demo.bat run will rebuild demo data from seed ^(6 users / 5 open + 1 closed room / 8 slots / 8 reservations^).
exit /b 0
