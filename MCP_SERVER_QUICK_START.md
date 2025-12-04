# MCP Server Quick Start Guide

## Installation

1. **Run the installation script:**
   ```cmd
   install_mcp_server.bat
   ```
   or
   ```powershell
   .\install_mcp_server.ps1
   ```

2. **Configure Jira credentials:**
   - Copy `mcp_server/env.example` to `mcp_server/.env`
   - Edit `.env` and add your Jira URL, username, and API token
   - Get API token from: https://id.atlassian.com/manage-profile/security/api-tokens

3. **Verify Perforce is configured:**
   ```cmd
   p4 info
   ```
   Should show your Perforce connection details.

## Usage in Cursor

### Configure MCP Server in Cursor

Add to your Cursor MCP configuration:

```json
{
  "mcpServers": {
    "perforce-jira": {
      "command": "python",
      "args": [
        "P4CursorIntegration/mcp_server/server.py"
      ],
      "env": {
        "P4PORT": "your-p4port",
        "P4USER": "your-username",
        "P4CLIENT": "your-client"
      }
    }
  }
}
```

### Example: Process a Change

1. Submit a Perforce changelist (e.g., #12345)
2. In Cursor, use the MCP tool `process_change`:
   - `changelist`: 12345
   - `jira_issue_key`: PROJ-123
   - `generate_tests`: true

The tool will:
- ✅ Retrieve changelist details
- ✅ Generate change description
- ✅ Post to Jira as comment
- ✅ Generate C++ unit test files

## Available Tools

### 1. get_perforce_change

Get details of a Perforce changelist.

**Usage in Cursor:**
```
Get Perforce changelist 12345
```
or
```
Use get_perforce_change with changelist 12345
```

**Parameters:**
- `changelist` (integer, required): The Perforce changelist number

**Example:**
- Changelist: `12345`

### 2. analyze_change

Analyze a Perforce change and generate a human-readable description.

**Usage in Cursor:**
```
Analyze Perforce changelist 12345
```
or
```
Use analyze_change with changelist 12345
```

**Parameters:**
- `changelist` (integer, required): The Perforce changelist number

**Example:**
- Changelist: `12345`

### 3. post_to_jira

Post a comment to a Jira issue.

**Usage in Cursor:**
```
Post comment "Fixed the bug" to Jira issue PROJ-123
```
or
```
Use post_to_jira with issue_key PROJ-123 and comment_text "Fixed the bug"
```

**Parameters:**
- `issue_key` (string, required): Jira issue key (e.g., "PROJ-123")
- `comment_text` (string, required): The comment text to post

**Example:**
- Issue Key: `PROJ-123`
- Comment Text: `"Fixed the bug in order processing"`

### 4. generate_unit_tests

Generate C++ unit tests based on a Perforce changelist.

**Usage in Cursor:**
```
Generate unit tests for changelist 12345
```
or
```
Use generate_unit_tests with changelist 12345
```

**Parameters:**
- `changelist` (integer, required): The Perforce changelist number
- `output_path` (string, optional): Output directory path for test files

**Example:**
- Changelist: `12345`
- Output Path (optional): `"C:/path/to/UnitTests/VC++"`

### 5. process_change

Complete workflow: get Perforce change, analyze it, post to Jira, and generate unit tests.

**Usage in Cursor:**
```
Process changelist 12345 and post to Jira issue PROJ-123
```
or
```
Use process_change with changelist 12345 and jira_issue_key PROJ-123
```

**Parameters:**
- `changelist` (integer, required): The Perforce changelist number
- `jira_issue_key` (string, required): Jira issue key to post the change description to
- `generate_tests` (boolean, optional): Whether to generate unit tests (default: true)
- `output_path` (string, optional): Output directory path for test files

**Example:**
- Changelist: `12345`
- Jira Issue Key: `PROJ-123`
- Generate Tests: `true` (default)
- Output Path (optional): `"C:/path/to/UnitTests/VC++"`

## Troubleshooting

- **Perforce not found**: Ensure `p4` is in PATH
- **Jira auth fails**: Check API token in `.env` file
- **Tests not generated**: Verify changelist contains C++ files

See `mcp_server/README.md` for detailed documentation.

