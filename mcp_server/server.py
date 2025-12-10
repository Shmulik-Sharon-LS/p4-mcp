"""
Main MCP server implementation.

Exposes tools for Perforce-Jira integration.
"""

import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

# Add the mcp_server directory to Python path for imports
# This allows the script to be run directly
mcp_server_dir = Path(__file__).parent
if str(mcp_server_dir) not in sys.path:
    sys.path.insert(0, str(mcp_server_dir))

# Now use absolute imports
from config import config
from perforce_client import PerforceClient
from jira_client import JiraClient
from change_analyzer import ChangeAnalyzer
from test_generator import TestGenerator


# Initialize clients
perforce_client = PerforceClient()
jira_client = JiraClient()
change_analyzer = ChangeAnalyzer(perforce_client, jira_client)
test_generator = TestGenerator(perforce_client)


# Create MCP server
app = Server("perforce-jira-mcp")


@app.list_tools()
async def list_tools() -> List[Tool]:
    """List available MCP tools."""
    return [
        Tool(
            name="analyze_change",
            description="Analyze a Perforce change and generate a clean HTML format for QA and Product teams with behavioral changes. Saves HTML file automatically. Works with both pending and submitted changelists.",
            inputSchema={
                "type": "object",
                "properties": {
                    "changelist": {
                        "type": "integer",
                        "description": "The Perforce changelist number (can be pending or submitted)"
                    },
                    "output_file": {
                        "type": "string",
                        "description": "Optional output file path for HTML. If not specified, saves to P4CursorIntegration/change_analysis_{changelist}.html"
                    }
                },
                "required": ["changelist"]
            }
        ),
        Tool(
            name="generate_unit_tests",
            description="Generate C++ unit tests based on a Perforce changelist. Works with both pending and submitted changelists.",
            inputSchema={
                "type": "object",
                "properties": {
                    "changelist": {
                        "type": "integer",
                        "description": "The Perforce changelist number (can be pending or submitted)"
                    },
                    "output_path": {
                        "type": "string",
                        "description": "Optional output directory path for test files"
                    }
                },
                "required": ["changelist"]
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """Handle tool calls."""
    
    if name == "analyze_change":
        changelist = arguments.get("changelist")
        output_file = arguments.get("output_file")
        
        if not changelist:
            return [TextContent(
                type="text",
                text="Error: changelist parameter is required"
            )]
        
        # Always generate HTML format for QA/Product with behavioral changes
        description = change_analyzer.analyze_change(changelist, include_qa_description=True, format_as_table=True)
        
        # Save to file if output_file is specified
        if output_file:
            try:
                os.makedirs(os.path.dirname(output_file) if os.path.dirname(output_file) else '.', exist_ok=True)
                with open(output_file, 'w', encoding='utf-8') as f:
                    f.write(description)
                return [TextContent(
                    type="text",
                    text=f"HTML analysis saved to: {output_file}\n\nOpen the file in your browser to view the analysis."
                )]
            except Exception as e:
                return [TextContent(
                    type="text",
                    text=f"Error saving file: {str(e)}\n\n{description}"
                )]
        
        # If no output file, save to default location
        default_output = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "P4CursorIntegration",
            f"change_analysis_{changelist}.html"
        )
        try:
            os.makedirs(os.path.dirname(default_output), exist_ok=True)
            with open(default_output, 'w', encoding='utf-8') as f:
                f.write(description)
            return [TextContent(
                type="text",
                text=f"HTML analysis generated and saved to:\n{default_output}\n\nOpen this file in any web browser to view the analysis with behavioral changes for QA and Product teams."
            )]
        except Exception as e:
            return [TextContent(
                type="text",
                text=f"Analysis generated. Error saving to default location: {str(e)}\n\n{description}"
            )]
    
    elif name == "generate_unit_tests":
        changelist = arguments.get("changelist")
        output_path = arguments.get("output_path")
        
        if not changelist:
            return [TextContent(
                type="text",
                text="Error: changelist parameter is required"
            )]
        
        generated_tests = test_generator.generate_tests(changelist, output_path)
        
        if not generated_tests:
            return [TextContent(
                type="text",
                text=f"No test files generated for changelist {changelist}"
            )]
        
        # Get Perforce client root (needed for path resolution and validation)
        client_root = perforce_client.get_client_root()
        
        # If output_path is not provided, we need client_root to resolve relative paths
        if not output_path:
            if not client_root:
                return [TextContent(
                    type="text",
                    text=f"Error: Could not determine Perforce client root. Please provide output_path parameter or ensure Perforce is configured correctly."
                )]
        
        # Write test files and add to Perforce
        results = []
        added_files = []
        
        for test_path, test_content in generated_tests:
            # Convert relative path to absolute if needed
            # If output_path was provided, test_path is already absolute
            # If output_path was not provided, test_path is relative and needs client_root
            if not os.path.isabs(test_path):
                if client_root:
                    # test_path is in format: UnitTests/VC++/UT_Runner_.../Src/UT_...
                    # Join with client_root to get full path
                    test_path = os.path.join(client_root, test_path)
                else:
                    # This shouldn't happen, but handle it gracefully
                    results.append(f"Warning: test_path is relative but no client_root available: {test_path}")
                    continue
            
            # Verify file is within Perforce client root (if we know the client root)
            if client_root:
                # Normalize paths for comparison
                normalized_test_path = os.path.normpath(test_path)
                normalized_client_root = os.path.normpath(client_root)
                if not normalized_test_path.startswith(normalized_client_root):
                    results.append(f"Warning: Generated file path is not under your Perforce client root ({client_root}). The file will be created at {test_path}, which is outside the client workspace. You may need to move the file to a location within your Perforce workspace or adjust your client mapping if you want to submit it to Perforce.")
            
            try:
                
                # Ensure directory exists
                os.makedirs(os.path.dirname(test_path), exist_ok=True)
                
                # Check if file exists - if so, append new tests instead of overwriting
                if os.path.exists(test_path):
                    success, message = perforce_client.checkout_file(test_path)
                    if success:
                        results.append(f"Checked out: {test_path}")
                    else:
                        results.append(f"Warning: {message}")
                    
                    # Read existing content
                    with open(test_path, 'r', encoding='utf-8') as f:
                        existing_content = f.read()
                    
                    # Extract existing test names to avoid duplicates
                    existing_test_names = set()
                    test_pattern = r'TEST\([^,]+,\s*(\w+)\)'
                    for match in re.finditer(test_pattern, existing_content):
                        existing_test_names.add(match.group(1))
                    
                    # Extract new test names from generated content
                    new_test_names = set()
                    for match in re.finditer(test_pattern, test_content):
                        new_test_names.add(match.group(1))
                    
                    # Extract all test blocks from generated content
                    # Find all TEST(...) declarations and extract complete test functions
                    new_tests = []
                    test_start_pattern = r'TEST\([^)]+\)'
                    test_starts = list(re.finditer(test_start_pattern, test_content))
                    
                    for i, test_start_match in enumerate(test_starts):
                        start_pos = test_start_match.start()
                        # Find the matching closing brace for this test
                        brace_count = 0
                        in_test = False
                        end_pos = start_pos
                        
                        for j in range(start_pos, len(test_content)):
                            if test_content[j] == '{':
                                brace_count += 1
                                in_test = True
                            elif test_content[j] == '}':
                                brace_count -= 1
                                if brace_count == 0 and in_test:
                                    end_pos = j + 1
                                    break
                        
                        # Extract the complete test block
                        if end_pos > start_pos:
                            test_block = test_content[start_pos:end_pos]
                            # Extract test name
                            match = re.search(r'TEST\([^,]+,\s*(\w+)\)', test_block)
                            if match:
                                test_name = match.group(1)
                                if test_name not in existing_test_names:
                                    new_tests.append(test_block)
                    
                    # If we have new tests, append them
                    if new_tests:
                        # Append new tests to existing content
                        new_tests_text = '\n\n' + '\n\n'.join(new_tests)
                        test_content = existing_content + new_tests_text
                        results.append(f"Added {len(new_tests)} new test(s) to: {test_path}")
                    else:
                        results.append(f"No new tests to add to: {test_path} (all tests already exist)")
                        test_content = existing_content  # Keep existing content
                else:
                    results.append(f"Created new file: {test_path}")
                
                # Write file (either new or updated)
                with open(test_path, 'w', encoding='utf-8') as f:
                    f.write(test_content)
                
                results.append(f"Generated: {test_path}")
                added_files.append(test_path)
            except Exception as e:
                results.append(f"Error writing {test_path}: {str(e)}")
        
        # Add files to Perforce changelist
        if added_files:
            # Create a new changelist for the generated tests
            cl_description = f"Generated unit tests for changelist {changelist}"
            new_cl = perforce_client.create_changelist(cl_description)
            
            if new_cl:
                results.append(f"\nCreated Perforce changelist: {new_cl}")
                results.append(f"Description: {cl_description}")
                
                # Add each file to the changelist
                for test_path in added_files:
                    success, message = perforce_client.add_file_to_changelist(test_path, new_cl)
                    if success:
                        results.append(f"Added to Perforce: {test_path}")
                    else:
                        results.append(f"Warning: {message}")
            else:
                # Try to add to default changelist if creation failed
                results.append("\nWarning: Could not create new changelist. Adding to default changelist.")
                for test_path in added_files:
                    success, message = perforce_client.add_file_to_changelist(test_path)
                    if success:
                        results.append(f"Added to Perforce: {test_path}")
                    else:
                        results.append(f"Warning: {message}")
        
        return [TextContent(
            type="text",
            text="\n".join(results)
        )]
    
    else:
        return [TextContent(
            type="text",
            text=f"Error: Unknown tool '{name}'"
        )]


async def main():
    """Main entry point for MCP server."""
    from mcp.server.stdio import stdio_server
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())

