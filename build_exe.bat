@echo off
setlocal
cd /d "%~dp0"

echo Building DeadlineManager.exe ...
python -m pip show pyinstaller >nul 2>nul
if errorlevel 1 (
    echo PyInstaller was not found. Installing it for the current user ...
    python -m pip install --user pyinstaller
    if errorlevel 1 goto :failed
)

python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --name DeadlineManager ^
    --icon "assets\icon.ico" ^
    --add-data "assets;assets" ^
    main.py
if errorlevel 1 goto :failed

echo.
echo Done. The application is at: dist\DeadlineManager\DeadlineManager.exe
echo Keep the whole dist\DeadlineManager folder together.
echo It has its own startup toggle in Settings.
echo.
pause
exit /b 0

:failed
echo.
echo Build failed. See the messages above.
echo.
pause
exit /b 1
