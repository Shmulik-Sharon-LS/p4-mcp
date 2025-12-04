# Installation script for Perforce-Jira MCP Server
# This script installs Python dependencies and sets up the MCP server

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Perforce-Jira MCP Server Installation" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if Python is installed
try {
    $pythonVersion = python --version 2>&1
    Write-Host "[OK] Python is installed: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python 3.8 or higher from https://www.python.org/" -ForegroundColor Yellow
    exit 1
}

# Check if pip is available
try {
    $pipVersion = pip --version 2>&1
    Write-Host "[OK] pip is available" -ForegroundColor Green
} catch {
    Write-Host "ERROR: pip is not available" -ForegroundColor Red
    Write-Host "Please install pip or reinstall Python with pip included" -ForegroundColor Yellow
    exit 1
}

Write-Host ""

# Change to mcp_server directory
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
$mcpServerPath = Join-Path $scriptPath "mcp_server"

if (-not (Test-Path $mcpServerPath)) {
    Write-Host "ERROR: mcp_server directory not found" -ForegroundColor Red
    exit 1
}

$requirementsPath = Join-Path $mcpServerPath "requirements.txt"
if (-not (Test-Path $requirementsPath)) {
    Write-Host "ERROR: requirements.txt not found in mcp_server directory" -ForegroundColor Red
    exit 1
}

Write-Host "Installing Python dependencies..." -ForegroundColor Yellow
Write-Host ""

Set-Location $mcpServerPath

try {
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host "ERROR: Failed to install dependencies" -ForegroundColor Red
        Write-Host "Please check your internet connection and try again" -ForegroundColor Yellow
        exit 1
    }
    Write-Host ""
    Write-Host "[OK] Dependencies installed successfully" -ForegroundColor Green
} catch {
    Write-Host ""
    Write-Host "ERROR: Failed to install dependencies: $_" -ForegroundColor Red
    exit 1
}

Write-Host ""

# Check Perforce configuration
Write-Host "Checking Perforce configuration..." -ForegroundColor Yellow
$p4Config = @{
    "P4PORT" = $env:P4PORT
    "P4USER" = $env:P4USER
    "P4CLIENT" = $env:P4CLIENT
}

foreach ($key in $p4Config.Keys) {
    if ([string]::IsNullOrEmpty($p4Config[$key])) {
        Write-Host "WARNING: $key environment variable is not set" -ForegroundColor Yellow
    } else {
        Write-Host "[OK] $key=$($p4Config[$key])" -ForegroundColor Green
    }
}

Write-Host ""

# Check Jira configuration
Write-Host "Checking Jira configuration..." -ForegroundColor Yellow
$jiraConfig = @{
    "JIRA_URL" = $env:JIRA_URL
    "JIRA_USERNAME" = $env:JIRA_USERNAME
    "JIRA_API_TOKEN" = $env:JIRA_API_TOKEN
}

foreach ($key in $jiraConfig.Keys) {
    if ([string]::IsNullOrEmpty($jiraConfig[$key])) {
        Write-Host "WARNING: $key environment variable is not set" -ForegroundColor Yellow
        if ($key -eq "JIRA_API_TOKEN") {
            Write-Host "  Get your API token from: https://id.atlassian.com/manage-profile/security/api-tokens" -ForegroundColor Cyan
        }
    } else {
        if ($key -eq "JIRA_API_TOKEN") {
            Write-Host "[OK] $key is set" -ForegroundColor Green
        } else {
            Write-Host "[OK] $key=$($jiraConfig[$key])" -ForegroundColor Green
        }
    }
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Installation Complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Configure Jira credentials (if not already set)" -ForegroundColor White
Write-Host "2. Create a .env file in mcp_server directory with:" -ForegroundColor White
Write-Host "   JIRA_URL=https://your-company.atlassian.net" -ForegroundColor Gray
Write-Host "   JIRA_USERNAME=your-email@company.com" -ForegroundColor Gray
Write-Host "   JIRA_API_TOKEN=your-api-token" -ForegroundColor Gray
Write-Host "3. Configure the MCP server in your MCP client" -ForegroundColor White
Write-Host "4. See README.md for usage instructions" -ForegroundColor White
Write-Host ""

