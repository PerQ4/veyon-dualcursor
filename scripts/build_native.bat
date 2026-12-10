@echo off
setlocal
cd /d "%~dp0..\rust\veyon-core"
if not exist "%VIRTUAL_ENV%\Scripts\python.exe" (
    echo Activate the Python virtualenv first.
    exit /b 1
)
maturin develop --release
if errorlevel 1 exit /b %errorlevel%
echo Rust core installed into %VIRTUAL_ENV%.
