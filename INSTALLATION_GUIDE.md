# Perforce + Cursor Integration - Installation Guide

## 🚀 Quick Installation (30 seconds)

### Option 1: Double-Click Installation (Easiest)
1. **Double-click** `install_p4_cursor.bat`
2. Wait for the script to complete
3. **Reload Cursor** (Ctrl+Shift+P → "Reload Window")
4. **Done!** Start editing files - they'll auto-checkout

### Option 2: PowerShell Installation
1. **Right-click** `install_p4_cursor.ps1` → "Run with PowerShell"
2. Or open PowerShell and run:
   ```powershell
   .\install_p4_cursor.ps1
   ```
3. **Reload Cursor** when done

## 📋 Prerequisites

The script automatically checks for these, but ensure you have:

- ✅ **Perforce command-line tools** installed and in PATH
- ✅ **Perforce connection** configured (P4PORT, P4USER, P4CLIENT)
- ✅ **Logged in** to Perforce (`p4 login`)
- ✅ **Cursor** or VS Code installed

## 🔍 What the Script Does

The installation script automatically:

1. ✅ **Verifies** Perforce installation and connection
2. ✅ **Detects** your Perforce server, user, and client
3. ✅ **Configures** Cursor settings for auto-checkout
4. ✅ **Sets up** file watchers for external changes (P4 reverts)
5. ✅ **Installs** Perforce extension (if available)
6. ✅ **Creates** helpful tasks and documentation

## 📁 Files Created/Modified

After installation, these files will be created:

```
.vscode/
  ├── settings.json      # Main Perforce configuration
  └── tasks.json        # Perforce refresh tasks

P4_CURSOR_QUICK_REF.md  # Quick reference guide
```

## 🎯 Usage After Installation

### Automatic Features (No Action Required)
- **Auto-checkout** when you edit files
- **Auto-checkout** when you save files
- **Auto-detect** when files are reverted in P4V
- **Auto-refresh** Source Control panel

### Manual Commands (If Needed)
- **Refresh Perforce status:** `Ctrl+Shift+P` → "Perforce: Refresh"
- **Check file status:** `Ctrl+Shift+G` (Source Control panel)
- **Run refresh task:** `Ctrl+Shift+P` → "Tasks: Run Task" → "P4 Refresh Status"

## 🧪 Testing the Installation

1. **Open any file** in your workspace
2. **Make a small edit** (add a comment)
3. **Save the file** (Ctrl+S)
4. **Check Source Control** (Ctrl+Shift+G)
   - File should show as "edited" (checked out)
5. **Verify in Perforce:**
   ```powershell
   p4 opened <filename>
   ```

## 🔧 Troubleshooting

### Issue: Script fails with "Perforce not found"
**Solution:**
- Install Perforce command-line tools
- Add Perforce to your system PATH
- Verify with: `p4 -V`

### Issue: Script fails with "Cannot connect to Perforce"
**Solution:**
- Check your Perforce connection: `p4 info`
- Ensure you're logged in: `p4 login`
- Verify P4PORT, P4USER, P4CLIENT environment variables

### Issue: Extension not installed automatically
**Solution:**
- Open Cursor
- Press `Ctrl+Shift+X`
- Search for "Perforce"
- Install "Perforce for VS Code" by slevesque

### Issue: Files don't auto-checkout
**Solution:**
1. Check Output panel: View → Output → Select "Perforce"
2. Verify extension is active (Perforce icon in status bar)
3. Try manual refresh: `Ctrl+Shift+P` → "Perforce: Refresh"
4. Check if file is in Perforce: `p4 files <filepath>`

### Issue: Files don't reload after P4 revert
**Solution:**
1. Close and reopen the file
2. Or use: `Ctrl+Shift+P` → "File: Revert File"
3. Check file watcher isn't excluding the file

## 🔄 Re-running the Installation

You can safely re-run the installation script:
- It will **update** existing settings
- It will **preserve** your custom settings (if any)
- It will **not** overwrite unrelated configurations

## 📝 Command-Line Options

```powershell
# Standard installation
.\install_p4_cursor.ps1

# Skip extension check (faster, if extension already installed)
.\install_p4_cursor.ps1 -SkipExtensionCheck

# Force reconfiguration (updates all settings)
.\install_p4_cursor.ps1 -Force
```

## 🌐 Multi-Workstation Deployment

To deploy on multiple workstations:

1. **Copy these files** to each workspace:
   - `install_p4_cursor.ps1`
   - `install_p4_cursor.bat`
   - `INSTALLATION_GUIDE.md` (this file)

2. **Run the installer** on each workstation
   - The script auto-detects Perforce settings
   - No manual configuration needed

3. **Verify** on each workstation:
   - Edit a file → Should auto-checkout
   - Revert in P4V → Should auto-reload

## 📞 Support

If you encounter issues:

1. **Check the Output panel** in Cursor (View → Output → "Perforce")
2. **Verify Perforce connection:** `p4 info`
3. **Check the quick reference:** `P4_CURSOR_QUICK_REF.md`
4. **Review script output** for specific error messages

## ✅ Verification Checklist

After installation, verify:

- [ ] Perforce connection works (`p4 info`)
- [ ] Cursor settings file exists (`.vscode/settings.json`)
- [ ] Perforce extension is installed (Extensions panel)
- [ ] Editing a file auto-checks it out
- [ ] Source Control panel shows Perforce status
- [ ] Reverting a file in P4V reloads it in Cursor

## 🎉 You're All Set!

Once installation is complete, you can:
- Edit files normally - they'll auto-checkout
- Revert files in P4V - Cursor will detect and reload
- Use Source Control panel for Perforce operations
- Enjoy seamless Perforce integration!

---

**Installation Script Version:** 1.0  
**Last Updated:** 2024

