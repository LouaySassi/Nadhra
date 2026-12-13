@echo off
cd /d "%~dp0"
set "MODE=%~1"
if /i "%MODE%"=="--lesson" set "MODE=--page"
if /i not "%MODE%"=="--no-build" if /i not "%MODE%"=="--page" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\build-app.ps1" || exit /b 1
)
set "APP=dock\bin\Release\net8.0-windows\Nadhra.Dock.exe"
if not exist "%APP%" (
    echo Build Nadhra first with demo.cmd --check
    exit /b 1
)
if /i "%~1"=="--check" (
    "%APP%" --check
    exit /b
)
if /i "%MODE%"=="--page" start "" "%~dp0demo\index.html"
echo Starting head control, mouth clicks and Tapra Scribe. Speech uses online credits.
start "" "%APP%" bar head --mouth + voice --tapra scribe
