@echo off
setlocal
cd /d "%~dp0"

:check_running
tasklist /FI "IMAGENAME eq DeadlineManager.exe" 2>nul | find /I "DeadlineManager.exe" >nul
if not errorlevel 1 (
    echo Deadline Manager is still running.
    echo Right-click its tray icon and choose Quit, then press any key to continue...
    pause >nul
    goto :check_running
)

echo Building DeadlineManager.exe ...
python -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo PyInstaller was not found. Installing it for the current user ...
    python -m pip install --user pyinstaller
    if errorlevel 1 goto :failed
)

python -m PyInstaller --noconfirm --clean DeadlineManager.spec
if errorlevel 1 goto :failed

echo.
echo Done. The application is at: dist\DeadlineManager\DeadlineManager.exe
echo Keep the whole dist\DeadlineManager folder together.
echo It has its own startup toggle in Settings.
echo.
echo Launching the new build ...
start "" "%~dp0dist\DeadlineManager\DeadlineManager.exe"
exit /b 0

:failed
echo.
echo Build failed. See the messages above.
echo.
pause
exit /b 1
