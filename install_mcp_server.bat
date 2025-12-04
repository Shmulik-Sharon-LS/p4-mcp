@echo off
REM Installation script for Perforce-Jira MCP Server
REM This script installs Python dependencies and sets up the MCP server

echo ========================================
echo Perforce-Jira MCP Server Installation
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher from https://www.python.org/
    pause
    exit /b 1
)

echo [OK] Python is installed
python --version

REM Check if pip is available
pip --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: pip is not available
    echo Please install pip or reinstall Python with pip included
    pause
    exit /b 1
)

echo [OK] pip is available
echo.

REM Change to mcp_server directory
cd /d "%~dp0mcp_server"
if not exist "requirements.txt" (
    echo ERROR: requirements.txt not found in mcp_server directory
    pause
    exit /b 1
)

echo Installing Python dependencies...
echo.

pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Failed to install dependencies
    echo Please check your internet connection and try again
    pause
    exit /b 1
)

echo.
echo [OK] Dependencies installed successfully
echo.

REM Check Perforce configuration
echo Checking Perforce configuration...
if "%P4PORT%"=="" (
    echo WARNING: P4PORT environment variable is not set
) else (
    echo [OK] P4PORT=%P4PORT%
)

if "%P4USER%"=="" (
    echo WARNING: P4USER environment variable is not set
) else (
    echo [OK] P4USER=%P4USER%
)

if "%P4CLIENT%"=="" (
    echo WARNING: P4CLIENT environment variable is not set
) else (
    echo [OK] P4CLIENT=%P4CLIENT%
)

echo.

REM Check Jira configuration
echo Checking Jira configuration...
if "%JIRA_URL%"=="" (
    echo WARNING: JIRA_URL environment variable is not set
    echo You will need to set this before using Jira features
) else (
    echo [OK] JIRA_URL=%JIRA_URL%
)

if "%JIRA_USERNAME%"=="" (
    echo WARNING: JIRA_USERNAME environment variable is not set
    echo You will need to set this before using Jira features
) else (
    echo [OK] JIRA_USERNAME=%JIRA_USERNAME%
)

if "%JIRA_API_TOKEN%"=="" (
    echo WARNING: JIRA_API_TOKEN environment variable is not set
    echo You will need to set this before using Jira features
    echo Get your API token from: https://id.atlassian.com/manage-profile/security/api-tokens
) else (
    echo [OK] JIRA_API_TOKEN is set
)

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Configure Jira credentials (if not already set)
echo 2. Create a .env file in mcp_server directory with:
echo    JIRA_URL=https://your-company.atlassian.net
echo    JIRA_USERNAME=your-email@company.com
echo    JIRA_API_TOKEN=your-api-token
echo 3. Configure the MCP server in your MCP client
echo 4. See README.md for usage instructions
echo.
pause

