@echo off
setlocal EnableExtensions
title CRBS Stop
set "ROOT=%~dp0"
cd /d "%ROOT%"

rem =====================================================================
rem  CRBS competition edition - stop local CRBS processes by listening port
rem  Usage: stop.bat [port ...]     default: 8080 (backend/demo) and 8081 (frontend)
rem  Example: stop.bat 8090         stop a demo instance running on port 8090
rem  Note: finds the PID that LISTENs on the port (IPv4 netstat line) and runs
rem        taskkill /F /T. If another user/sandbox session owns the process,
rem        Windows may deny the kill (Access denied) - then close that window
rem        or press Ctrl+C in it instead.
rem  NOTE: ASCII-only on purpose (works on any Windows code page).
rem =====================================================================
set "PORTS=%*"
if "%PORTS%"=="" set "PORTS=8080 8081"
set "FOUND=0"
for %%P in (%PORTS%) do (
  for /f "tokens=5" %%A in ('netstat -ano ^| findstr /C:":%%P " ^| findstr /C:"LISTENING" ^| findstr /V /C:"[::]"') do (
    echo [STOP] port %%P - PID %%A
    taskkill /PID %%A /F /T >nul 2>&1
    if errorlevel 1 (
      echo [WARN] Could not stop PID %%A ^(Access denied or already exited^).
    ) else (
      set "FOUND=1"
    )
  )
)
if "%FOUND%"=="0" (
  echo No CRBS process could be stopped on port^(s^) %PORTS%.
) else (
  echo [OK] Stop signal sent. Wait a moment before restarting.
)
exit /b 0
