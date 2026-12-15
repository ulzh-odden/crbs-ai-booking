@echo off
setlocal EnableExtensions
title CRBS Demo - H2 (no MySQL required)
set "ROOT=%~dp0"
cd /d "%ROOT%"

rem =====================================================================
rem  CRBS competition edition - one-click demo launcher (H2 file DB)
rem  Usage: start-demo.bat [port] [--no-browser]
rem         default port 8080; env PORT or .env can override
rem  Behavior:
rem    - builds the jar if missing (mvn clean package -DskipTests)
rem    - WIPES data\ before start: demo data resets on every start
rem      (6 users / 5 open + 1 closed room / 8 slots / 8 reservations)
rem    - starts Spring Boot with --spring.profiles.active=demo
rem    - opens http://localhost:<port>/ in the browser (unless --no-browser)
rem    - Ctrl+C stops; or run "stop.bat <port>" in another window
rem  NOTE: this file is intentionally ASCII-only so it works on any Windows
rem        code page. Chinese docs: README.md / deploy/ deployment guide.
rem =====================================================================

rem ---- load .env if present (optional for demo profile) ----
if exist ".env" (
  for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
    if not "%%~A"=="" if not defined %%~A set "%%~A=%%~B"
  )
)

rem ---- args: port / --no-browser ----
set "DEMO_PORT="
set "NO_BROWSER="
for %%X in (%*) do (
  if /i "%%~X"=="--no-browser" (
    set "NO_BROWSER=1"
  ) else (
    if not defined DEMO_PORT set "DEMO_PORT=%%~X"
  )
)
if not defined DEMO_PORT if defined PORT set "DEMO_PORT=%PORT%"
if not defined DEMO_PORT set "DEMO_PORT=8080"
set "PORT=%DEMO_PORT%"

rem ---- JDK / jar ----
if not defined JAVA_HOME if exist "E:\20970\bin\java.exe" set "JAVA_HOME=E:\20970"
if not defined JAVA_HOME (
  echo [ERROR] JAVA_HOME is not set. Install JDK 17 and set JAVA_HOME, or run on Linux/macOS with start-demo.sh.
  exit /b 1
)
set "JAVA_EXE=%JAVA_HOME%\bin\java.exe"
if not exist "%JAVA_EXE%" (
  echo [ERROR] Cannot find %JAVA_EXE%. Check JAVA_HOME.
  exit /b 1
)
set "JAR=booking-backend\target\booking-backend-1.0.0.jar"

if not exist "%JAR%" (
  echo [1/3] Jar not found: %JAR%
  echo       Building with Maven. First run downloads dependencies, about 1-3 minutes...
  call :build
  if errorlevel 1 (
    echo [ERROR] Build failed. Check Maven / JDK / network and retry.
    exit /b 1
  )
) else (
  echo [1/3] Found %JAR%.
)

echo [2/3] Resetting demo data: removing data\ (seed rebuilt on startup)...
if exist "data" rmdir /s /q "data"
if not exist "data" mkdir "data"

set "SPRING_PROFILES_ACTIVE=demo"
if not defined DEMO_DB_PATH set "DEMO_DB_PATH=./data/crbs"

echo [3/3] Starting CRBS demo server (H2 file DB, no MySQL required)...
echo.
echo   Home     : http://localhost:%DEMO_PORT%/
echo   AI page  : http://localhost:%DEMO_PORT%/ai-assistant.html
echo   Accounts : admin / 123456 (admin)   student01~student05 / 123456 (student)
echo   Stop     : Ctrl+C, or run "stop.bat %DEMO_PORT%" in another window
echo   Boundary : single-user / limited-concurrency demo; data resets each start
echo   Docs     : README.md, deploy\ deployment guide, deploy\demo-test.md
echo.
if not defined NO_BROWSER if not defined CRBS_NO_BROWSER start "" "http://localhost:%DEMO_PORT%/"

"%JAVA_EXE%" -jar "%JAR%" --spring.profiles.active=demo --server.port=%DEMO_PORT%
set "RC=%ERRORLEVEL%"
echo.
echo Server stopped ^(exit code %RC%^).
exit /b %RC%

:build
where mvn >nul 2>nul
if errorlevel 1 (
  echo [ERROR] mvn not found in PATH. Install Maven 3.9+ first.
  exit /b 1
)
if exist "..\.mvn-settings.xml" (
  call mvn -B -s "..\.mvn-settings.xml" -f "booking-backend\pom.xml" clean package -DskipTests
) else (
  call mvn -B -f "booking-backend\pom.xml" clean package -DskipTests
)
exit /b %ERRORLEVEL%
