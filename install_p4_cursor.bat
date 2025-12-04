@echo off
REM ============================================================================
REM Perforce + Cursor Integration - Quick Installer
REM ============================================================================
REM Double-click this file to automatically set up Perforce integration
REM ============================================================================

echo.
echo ========================================
echo Perforce + Cursor Integration Setup
echo ========================================
echo.

REM Check if PowerShell is available
powershell -Command "Write-Host 'Checking PowerShell...'" >nul 2>&1
if errorlevel 1 (
    echo ERROR: PowerShell is not available
    echo Please install PowerShell and try again
    pause
    exit /b 1
)

REM Run the installation script
echo Running installation script...
echo.

powershell -ExecutionPolicy Bypass -File "%~dp0install_p4_cursor.ps1"

if errorlevel 1 (
    echo.
    echo ERROR: Installation failed
    echo Please check the error messages above
    pause
    exit /b 1
) else (
    echo.
    echo Installation completed successfully!
    echo.
)

pause

