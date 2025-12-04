# Perforce-Jira MCP Integration Server

MCP (Model Context Protocol) server that integrates Perforce change numbers with Jira, automatically generates change descriptions from code diffs, and creates C++ unit tests using Google Test framework.

## Features

- **Perforce Integration**: Retrieve changelist details, diffs, and file information
- **Jira Integration**: Post change descriptions as comments to Jira issues
- **Change Analysis**: Automatically generate human-readable descriptions from code changes
- **Test Generation**: Generate C++ Google Test skeletons based on code changes

## Prerequisites

- Python 3.8 or higher
- Perforce command-line tools (`p4`) installed and in PATH
- Perforce environment variables configured:
  - `P4PORT` - Perforce server address
  - `P4USER` - Perforce username
  - `P4CLIENT` - Perforce client name
- Jira instance with API access
- Jira API token (see Configuration section)

## Installation

### Option 1: Using Installation Script (Recommended)

1. **Windows (Batch):**
   ```cmd
   install_mcp_server.bat
   ```

2. **Windows (PowerShell):**
   ```powershell
   .\install_mcp_server.ps1
   ```

### Option 2: Manual Installation

1. **Install Python dependencies:**
   ```bash
   cd P4CursorIntegration/mcp_server
   pip install -r requirements.txt
   ```

2. **Configure environment variables** (see Configuration section)

3. **Verify installation:**
   ```bash
   python server.py --help
   ```

## Configuration

### Environment Variables

Create a `.env` file in the `mcp_server` directory or set these environment variables:

```bash
# Jira Configuration
JIRA_URL=https://your-company.atlassian.net
JIRA_USERNAME=your-email@company.com
JIRA_API_TOKEN=your-api-token

# Perforce Configuration (usually already set)
P4PORT=server:port
P4USER=username
P4CLIENT=client-name

# Optional: Test Output Path
TEST_OUTPUT_BASE=C:/path/to/UnitTests/VC++
```

### Getting Jira API Token

1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Give it a label (e.g., "MCP Server")
4. Copy the token and use it as `JIRA_API_TOKEN`

## Usage

### Running the MCP Server

The server runs as a stdio-based MCP server. It should be configured in your MCP client (e.g., Cursor) to run:

```bash
python P4CursorIntegration/mcp_server/server.py
```

### Available Tools

#### 1. `get_perforce_change`

Retrieve details of a Perforce changelist.

**Parameters:**
- `changelist` (integer): The Perforce changelist number

**Example:**
```json
{
  "changelist": 12345
}
```

#### 2. `analyze_change`

Analyze a Perforce change and generate a human-readable description.

**Parameters:**
- `changelist` (integer): The Perforce changelist number

**Example:**
```json
{
  "changelist": 12345
}
```

#### 3. `post_to_jira`

Post a comment to a Jira issue.

**Parameters:**
- `issue_key` (string): Jira issue key (e.g., "PROJ-123")
- `comment_text` (string): The comment text to post

**Example:**
```json
{
  "issue_key": "PROJ-123",
  "comment_text": "This change fixes the bug..."
}
```

#### 4. `generate_unit_tests`

Generate C++ unit tests based on a Perforce changelist.

**Parameters:**
- `changelist` (integer): The Perforce changelist number
- `output_path` (string, optional): Output directory path for test files

**Example:**
```json
{
  "changelist": 12345,
  "output_path": "C:/path/to/UnitTests/VC++"
}
```

#### 5. `process_change`

Complete workflow: get Perforce change, analyze it, post to Jira, and generate unit tests.

**Parameters:**
- `changelist` (integer): The Perforce changelist number
- `jira_issue_key` (string): Jira issue key to post the change description to
- `generate_tests` (boolean, optional): Whether to generate unit tests (default: true)
- `output_path` (string, optional): Output directory path for test files

**Example:**
```json
{
  "changelist": 12345,
  "jira_issue_key": "PROJ-123",
  "generate_tests": true,
  "output_path": "C:/path/to/UnitTests/VC++"
}
```

## Workflow Example

1. **Submit a Perforce changelist** (e.g., changelist 12345)
2. **Use `process_change` tool** with the changelist number and Jira issue key
3. **The tool will:**
   - Retrieve changelist details from Perforce
   - Analyze code changes and generate description
   - Post description as comment to Jira issue
   - Generate C++ unit test files

## Generated Test Files

Test files are generated in the following structure:

```
UnitTests/VC++/UT_Runner_<Module>/Tests/UT_<ClassName>_Tests.cpp
```

The generated tests follow your existing Google Test patterns:
- Include necessary headers
- Use `TEST()` macros
- Follow the Stage 1-4 pattern (Set up, Exercise, Validate, Tear down)
- Include TODO comments for test implementation

## Troubleshooting

### Perforce Connection Issues

- Verify Perforce is installed: `p4 -V`
- Check environment variables: `p4 info`
- Ensure you're logged in: `p4 login`

### Jira Connection Issues

- Verify Jira URL is correct (include `https://`)
- Check API token is valid
- Ensure user has permission to comment on the issue
- Test connection: Use `post_to_jira` with a test issue

### Test Generation Issues

- Verify Perforce changelist contains C++ source files
- Check output directory permissions
- Ensure template file exists: `templates/gtest_template.cpp`

### MCP Server Not Starting

- Verify Python 3.8+ is installed: `python --version`
- Check dependencies are installed: `pip list`
- Review error messages in console output

## File Structure

```
P4CursorIntegration/mcp_server/
├── __init__.py
├── server.py              # Main MCP server
├── perforce_client.py      # Perforce integration
├── jira_client.py          # Jira integration
├── change_analyzer.py      # Change description generator
├── test_generator.py      # Unit test generator
├── config.py               # Configuration management
├── templates/              # Test templates
│   └── gtest_template.cpp
├── requirements.txt        # Python dependencies
└── README.md               # This file
```

## Development

### Running Tests

```bash
# Test Perforce connection
python -c "from mcp_server.perforce_client import PerforceClient; c = PerforceClient(); print(c.get_change(12345))"

# Test Jira connection
python -c "from mcp_server.jira_client import JiraClient; c = JiraClient(); print(c.get_issue('PROJ-123'))"
```

### Adding New Features

1. Add new tool in `server.py` `list_tools()` method
2. Implement handler in `server.py` `call_tool()` method
3. Add supporting functions in appropriate client modules
4. Update documentation

## License

Copyright (C) 2024, Softov Advanced Systems LTD

## Support

For issues or questions:
1. Check the troubleshooting section
2. Review error messages in console output
3. Verify configuration settings
4. Check Perforce and Jira connectivity

