# ============================================================================
# Perforce + Cursor Integration - Automated Installation Script
# ============================================================================
# This script automatically configures Perforce integration with Cursor
# Run this script once per workstation to set up the integration
#
# Usage:
#   .\install_p4_cursor.ps1              # Standard installation
#   .\install_p4_cursor.ps1 -Force       # Force reconfiguration
# ============================================================================

param(
    [switch]$Force = $false
)

$ErrorActionPreference = "Stop"
$script:Success = $true
$script:Warnings = @()

function Write-Step {
    param([string]$Message, [string]$Color = "Yellow")
    Write-Host "`n[$Message]" -ForegroundColor $Color
    Write-Host ("=" * ($Message.Length + 2)) -ForegroundColor $Color
}

function Write-Success {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-Error {
    param([string]$Message)
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    $script:Success = $false
}

function Write-Warning {
    param([string]$Message)
    Write-Host "[WARNING] $Message" -ForegroundColor Yellow
    $script:Warnings += $Message
}

function Write-Info {
    param([string]$Message)
    Write-Host "  $Message" -ForegroundColor Gray
}

# ============================================================================
# Step 1: Check Prerequisites
# ============================================================================
Write-Step "Step 1: Checking Prerequisites"

# Check if Perforce is installed
Write-Info "Checking Perforce installation..."
try {
    $p4Version = p4 -V 2>&1 | Select-Object -First 1
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Perforce is installed"
        Write-Info $p4Version
    } else {
        throw "Perforce command failed"
    }
} catch {
    Write-Error "Perforce is not installed or not in PATH"
    Write-Info "Please install Perforce command-line tools first"
    Write-Info "Download from: https://www.perforce.com/downloads"
    exit 1
}

# Check Perforce connection
Write-Info "Checking Perforce connection..."
try {
    $p4Info = p4 info 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Cannot connect to Perforce"
    }
    
    # Parse Perforce info
    $p4Port = ($p4Info | Select-String "Server address:" | ForEach-Object { $_.Line -replace ".*Server address:\s*", "" }).Trim()
    $p4User = ($p4Info | Select-String "User name:" | ForEach-Object { $_.Line -replace ".*User name:\s*", "" }).Trim()
    $p4Client = ($p4Info | Select-String "Client name:" | ForEach-Object { $_.Line -replace ".*Client name:\s*", "" }).Trim()
    $p4Root = ($p4Info | Select-String "Client root:" | ForEach-Object { $_.Line -replace ".*Client root:\s*", "" }).Trim()
    
    if ([string]::IsNullOrEmpty($p4Port) -or [string]::IsNullOrEmpty($p4User) -or [string]::IsNullOrEmpty($p4Client)) {
        throw "Could not parse Perforce connection info"
    }
    
    Write-Success "Perforce connection verified"
    Write-Info "Server: $p4Port"
    Write-Info "User: $p4User"
    Write-Info "Client: $p4Client"
    Write-Info "Root: $p4Root"
    
} catch {
    Write-Error "Cannot connect to Perforce server"
    Write-Info "Error: $_"
    Write-Info "Please ensure:"
    Write-Info "  1. You are logged in: p4 login"
    Write-Info "  2. Your P4PORT, P4USER, and P4CLIENT are set correctly"
    Write-Info "  3. You have network access to the Perforce server"
    exit 1
}

# Check if Cursor/VS Code is installed (optional check)
Write-Info "Checking for Cursor/VS Code..."
$codePath = $null
$possiblePaths = @(
    "$env:LOCALAPPDATA\Programs\cursor\Cursor.exe",
    "$env:LOCALAPPDATA\Programs\Microsoft VS Code\Code.exe",
    "${env:ProgramFiles}\Cursor\Cursor.exe",
    "${env:ProgramFiles}\Microsoft VS Code\Code.exe",
    "${env:ProgramFiles(x86)}\Microsoft VS Code\Code.exe"
)

foreach ($path in $possiblePaths) {
    if (Test-Path $path) {
        $codePath = $path
        Write-Success "Found Cursor/VS Code at: $path"
        break
    }
}

if (-not $codePath) {
    Write-Warning "Cursor or VS Code not found in common locations"
    Write-Info "Please ensure Cursor is installed from: https://cursor.sh"
    Write-Info "Continuing with configuration anyway..."
}

# ============================================================================
# Step 2: Set Environment Variables
# ============================================================================
Write-Step "Step 2: Setting Perforce Environment Variables"

Write-Info "Setting system environment variables for Perforce..."

# Check if running as administrator
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Warning "Administrator privileges required to set system environment variables"
    Write-Info "The script will set user-level environment variables instead"
    Write-Info "To set system-wide variables, run this script as Administrator"
    $scope = "User"
} else {
    Write-Info "Running as Administrator - will set system-wide environment variables"
    $scope = "Machine"
}

try {
    # Set P4PORT
    [System.Environment]::SetEnvironmentVariable("P4PORT", $p4Port, $scope)
    Write-Success "Set P4PORT = $p4Port"
    
    # Set P4USER
    [System.Environment]::SetEnvironmentVariable("P4USER", $p4User, $scope)
    Write-Success "Set P4USER = $p4User"
    
    # Set P4CLIENT
    [System.Environment]::SetEnvironmentVariable("P4CLIENT", $p4Client, $scope)
    Write-Success "Set P4CLIENT = $p4Client"
    
    Write-Info ""
    Write-Info "Environment variables set successfully!"
    Write-Info "Note: You may need to restart your terminal/PowerShell for changes to take effect"
    Write-Info "Or run: refreshenv (if you have Chocolatey) or restart your session"
    
} catch {
    Write-Error "Failed to set environment variables: $_"
    Write-Info "You can set them manually:"
    Write-Info "  setx P4PORT $p4Port"
    Write-Info "  setx P4USER $p4User"
    Write-Info "  setx P4CLIENT $p4Client"
}

# ============================================================================
# Step 3: Create/Update .vscode Directory
# ============================================================================
Write-Step "Step 3: Setting Up Workspace Configuration"

$workspaceRoot = $PWD.Path
$vscodeDir = Join-Path $workspaceRoot ".vscode"
$settingsFile = Join-Path $vscodeDir "settings.json"
$tasksFile = Join-Path $vscodeDir "tasks.json"

# Create .vscode directory if it doesn't exist
if (-not (Test-Path $vscodeDir)) {
    New-Item -ItemType Directory -Path $vscodeDir -Force | Out-Null
    Write-Success "Created .vscode directory"
} else {
    Write-Success ".vscode directory exists"
}

# ============================================================================
# Step 4: Configure Settings
# ============================================================================
Write-Step "Step 4: Configuring Cursor Settings"

# Read existing settings or create new
$settings = @{}
if (Test-Path $settingsFile) {
    try {
        $existingContent = Get-Content $settingsFile -Raw
        $settings = $existingContent | ConvertFrom-Json -AsHashtable
        Write-Info "Loaded existing settings.json"
    } catch {
        Write-Warning "Could not parse existing settings.json, creating new one"
        $settings = @{}
    }
} else {
    Write-Info "Creating new settings.json"
}

# Update Perforce connection settings (only valid, essential settings)
$settings["perforce.port"] = $p4Port
$settings["perforce.user"] = $p4User
$settings["perforce.client"] = $p4Client

# Auto-checkout with prompt
$settings["perforce.editOnFileModified"] = $true
$settings["perforce.editOnFileSave"] = $true

# Automatic behaviors
$settings["perforce.addOnFileCreate"] = $true
$settings["perforce.deleteOnFileDelete"] = $true
$settings["perforce.activationMode"] = "always"

# Auto-reload files when changed externally (P4 reverts)
$settings["files.autoSave"] = "afterDelay"
$settings["files.autoSaveDelay"] = 1000

# File watcher settings
$settings["files.watcherExclude"] = @{
    "**/.p4/**" = $true
    "**/.p4config" = $true
}

# Source Control settings
$settings["scm.autoReveal"] = $true
$settings["scm.diffDecorations"] = "all"
$settings["scm.diffDecorationsGutterVisibility"] = "always"

# Convert to JSON with proper formatting
try {
    $settingsJson = $settings | ConvertTo-Json -Depth 10
    
    # Ensure clean JSON (remove any potential PowerShell code artifacts)
    # This regex ensures we only have valid JSON content
    $settingsJson = $settingsJson -replace '(?m)^\s*param\(.*$', '' -replace '(?m)^\s*\$match.*$', '' -replace '(?m)^\s*-replace.*$', ''
    $settingsJson = $settingsJson.Trim()
    
    # Validate JSON is not empty
    if ([string]::IsNullOrWhiteSpace($settingsJson) -or $settingsJson -notmatch '^\s*\{') {
        throw "Generated JSON is invalid or empty"
    }
    
    # Write settings file
    Set-Content -Path $settingsFile -Value $settingsJson -Encoding UTF8 -NoNewline
    Write-Success "Settings configured successfully"
    Write-Info "Updated: $settingsFile"
} catch {
    Write-Error "Failed to write settings.json: $_"
    Write-Info "Attempting to create clean settings file..."
    
    # Create a clean settings file manually as fallback (only valid settings)
    $cleanSettings = @{
        "perforce.port" = $p4Port
        "perforce.user" = $p4User
        "perforce.client" = $p4Client
        "perforce.editOnFileModified" = $true
        "perforce.editOnFileSave" = $true
        "perforce.addOnFileCreate" = $true
        "perforce.deleteOnFileDelete" = $true
        "perforce.activationMode" = "always"
        "files.autoSave" = "afterDelay"
        "files.autoSaveDelay" = 1000
        "files.watcherExclude" = @{
            "**/.p4/**" = $true
            "**/.p4config" = $true
        }
        "scm.autoReveal" = $true
        "scm.diffDecorations" = "all"
        "scm.diffDecorationsGutterVisibility" = "always"
    }
    
    try {
        $cleanJson = $cleanSettings | ConvertTo-Json -Depth 10
        Set-Content -Path $settingsFile -Value $cleanJson -Encoding UTF8 -NoNewline
        Write-Success "Created clean settings file"
    } catch {
        Write-Error "Failed to create settings file: $_"
        exit 1
    }
}

# ============================================================================
# Step 5: Configure Tasks
# ============================================================================
Write-Step "Step 5: Setting Up Tasks"

$tasksConfig = @{
    version = "2.0.0"
    tasks = @(
        @{
            label = "P4 Refresh Status"
            type = "shell"
            command = "p4"
            args = @("status")
            problemMatcher = @()
            presentation = @{
                reveal = "silent"
                panel = "dedicated"
                showReuseMessage = $false
                clear = $true
            }
            runOptions = @{
                runOn = "folderOpen"
            }
        },
        @{
            label = "P4 Refresh Current File"
            type = "shell"
            command = "p4"
            args = @("fstat", "`${file}")
            problemMatcher = @()
            presentation = @{
                reveal = "never"
                panel = "dedicated"
                showReuseMessage = $false
                clear = $true
            }
        }
    )
}

try {
    $tasksJson = $tasksConfig | ConvertTo-Json -Depth 10
    Set-Content -Path $tasksFile -Value $tasksJson -Encoding UTF8
    Write-Success "Tasks configured successfully"
    Write-Info "Created: $tasksFile"
} catch {
    Write-Warning "Failed to create tasks.json: $_"
}

# ============================================================================
# Step 6: Create Quick Reference File
# ============================================================================
Write-Step "Step 6: Creating Documentation"

$readmeContent = @"
# Perforce + Cursor Integration - Quick Reference

## [OK] Setup Complete!

Your workspace is now configured for automatic Perforce integration.

### What's Configured:
- [OK] Automatic file checkout on edit
- [OK] Automatic file checkout on save
- [OK] Auto-detection of external changes (P4 reverts)
- [OK] Source Control panel integration
- [OK] Perforce refresh tasks

### Your Perforce Connection:
- **Server:** $p4Port
- **User:** $p4User
- **Client:** $p4Client
- **Root:** $p4Root

### Quick Commands:
- **Check Perforce status:** \`p4 status\`
- **Check if file is checked out:** \`p4 opened <filename>\`
- **Refresh in Cursor:** Ctrl+Shift+P → "Perforce: Refresh"

### Testing:
1. Open any file in Cursor
2. Make an edit and save
3. File should automatically checkout in Perforce
4. Check Source Control panel (Ctrl+Shift+G) to see status

### If Files Don't Auto-Checkout:
1. Check Output panel: View → Output → Select "Perforce"
2. Verify extension is active (look for Perforce icon in status bar)
3. Try manual refresh: Ctrl+Shift+P → "Perforce: Refresh"

### Detecting External Changes:
When you revert a file in P4V or command line:
- Cursor will detect the change automatically
- File will reload if open
- Source Control panel will update

### Need Help?
- Check the Output panel for errors
- Verify Perforce connection: \`p4 info\`
- Check extension status in Extensions panel

---
*Configuration generated on: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")*
"@

$readmeFile = Join-Path $workspaceRoot "P4_CURSOR_QUICK_REF.md"
Set-Content -Path $readmeFile -Value $readmeContent -Encoding UTF8
Write-Success "Documentation created"
Write-Info "See: P4_CURSOR_QUICK_REF.md"

# ============================================================================
# Summary
# ============================================================================
Write-Step "Installation Summary" "Cyan"

if ($script:Success) {
    Write-Host "`n[SUCCESS] INSTALLATION COMPLETE!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Yellow
    Write-Host "  1. Install Perforce extension manually:" -ForegroundColor White
    Write-Host "     - Open Cursor" -ForegroundColor Gray
    Write-Host "     - Press Ctrl+Shift+X (or View → Extensions)" -ForegroundColor Gray
    Write-Host "     - Search for 'Perforce' and install 'Perforce for VS Code' by slevesque" -ForegroundColor Gray
    Write-Host "  2. Restart your terminal/PowerShell to load environment variables" -ForegroundColor White
    Write-Host "  3. Reload Cursor window (Ctrl+Shift+P → 'Reload Window')" -ForegroundColor White
    Write-Host "  4. Verify Perforce extension is active (check status bar)" -ForegroundColor White
    Write-Host "  5. Test by editing a file - it should auto-checkout" -ForegroundColor White
    Write-Host ""
    Write-Host "Configuration files:" -ForegroundColor Yellow
    Write-Host "  • .vscode/settings.json - Main configuration" -ForegroundColor Gray
    Write-Host "  • .vscode/tasks.json - Perforce tasks" -ForegroundColor Gray
    Write-Host "  • P4_CURSOR_QUICK_REF.md - Quick reference" -ForegroundColor Gray
    Write-Host ""
    Write-Host "Environment variables set:" -ForegroundColor Yellow
    Write-Host "  • P4PORT = $p4Port" -ForegroundColor Gray
    Write-Host "  • P4USER = $p4User" -ForegroundColor Gray
    Write-Host "  • P4CLIENT = $p4Client" -ForegroundColor Gray
} else {
    Write-Host "`n[WARNING] INSTALLATION COMPLETED WITH ERRORS" -ForegroundColor Yellow
    Write-Host "Please review the errors above and fix them manually" -ForegroundColor Yellow
}

if ($script:Warnings.Count -gt 0) {
    Write-Host ""
    Write-Host "Warnings:" -ForegroundColor Yellow
    foreach ($warning in $script:Warnings) {
        Write-Host "  • $warning" -ForegroundColor Gray
    }
}

Write-Host ""
Write-Host "For detailed documentation, see: P4_CURSOR_QUICK_REF.md" -ForegroundColor Cyan
Write-Host ""

