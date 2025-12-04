"""
Perforce client integration.

Handles communication with Perforce to retrieve change details.
"""

import os
import subprocess
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime


@dataclass
class PerforceFile:
    """Represents a file in a Perforce change."""
    depot_path: str
    action: str  # add, edit, delete, etc.
    file_type: str
    revision: Optional[int] = None


@dataclass
class PerforceChange:
    """Represents a Perforce changelist."""
    changelist: int
    description: str
    author: str
    date: datetime
    files: List[PerforceFile]
    status: str  # pending, submitted


class PerforceClient:
    """Client for interacting with Perforce."""
    
    def __init__(self):
        """Initialize Perforce client."""
        self.p4_command = "p4"
    
    def _run_p4_command(self, command: List[str], capture_output: bool = True) -> Tuple[int, str, str]:
        """
        Run a Perforce command.
        
        Args:
            command: List of command arguments
            capture_output: Whether to capture output
            
        Returns:
            Tuple of (returncode, stdout, stderr)
        """
        try:
            result = subprocess.run(
                [self.p4_command] + command,
                capture_output=capture_output,
                text=True,
                timeout=30
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Command timed out"
        except FileNotFoundError:
            return -1, "", f"Perforce command '{self.p4_command}' not found"
        except Exception as e:
            return -1, "", str(e)
    
    def get_change(self, changelist: int) -> Optional[PerforceChange]:
        """
        Get details of a Perforce changelist.
        Works with both pending and submitted changelists.
        
        Args:
            changelist: The changelist number (can be pending or submitted)
            
        Returns:
            PerforceChange object or None if not found
        """
        returncode, stdout, stderr = self._run_p4_command(["describe", str(changelist)])
        
        if returncode != 0:
            return None
        
        return self._parse_describe_output(stdout, changelist)
    
    def _parse_describe_output(self, output: str, changelist: int) -> Optional[PerforceChange]:
        """
        Parse the output of 'p4 describe' command.
        
        Args:
            output: The stdout from p4 describe
            changelist: The changelist number
            
        Returns:
            Parsed PerforceChange object
        """
        lines = output.split('\n')
        
        # Extract description
        description_lines = []
        files = []
        author = ""
        date_str = ""
        status = "submitted"
        
        in_description = False
        in_files = False
        found_changelist_header = False
        
        for line in lines:
            # Check for changelist header
            if line.startswith(f"Change {changelist}"):
                found_changelist_header = True
                # Extract status
                if "pending" in line.lower():
                    status = "pending"
                # Extract author - format: "Change 999990 by shmulik@jenkins..."
                match = re.search(r"by\s+([^@\s]+)", line)
                if match:
                    author = match.group(1)
                # Extract date - format: "on 2025/11/04 18:06:53"
                match = re.search(r"on\s+(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})", line)
                if match:
                    date_str = match.group(1)
                continue
            
            # After changelist header, the next non-empty indented line is usually the description
            if found_changelist_header and not in_files and line.strip() and not line.strip().startswith("Affected files"):
                # If line is indented (starts with spaces) and not a section header, it's description
                if line.startswith(' ') or line.startswith('\t'):
                    description_lines.append(line.strip())
                    in_description = True
                    continue
                # If we hit a section that's not indented, stop description
                if not line.startswith(' ') and not line.startswith('\t') and line.strip():
                    in_description = False
            
            # Extract author - format: "Change by user" (fallback)
            if line.startswith("Change by"):
                match = re.search(r"Change by (\S+)", line)
                if match:
                    author = match.group(1)
                continue
            
            # Extract date - format: "Change on 2025/11/04 18:06:53" (fallback)
            if line.startswith("Change on"):
                match = re.search(r"Change on (\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})", line)
                if match:
                    date_str = match.group(1)
                continue
            
            # Files section
            if line.strip().startswith("Affected files"):
                in_description = False
                in_files = True
                continue
            
            # Stop parsing files when we hit "Differences" section
            if line.strip().startswith("Differences"):
                in_files = False
                continue
            
            if in_files and line.strip():
                # Parse file line: ... //depot/path#revision action
                # Format can be: ... //path#rev action  or  //path#rev - action
                line_clean = line.strip()
                if line_clean.startswith('...'):
                    line_clean = line_clean[3:].strip()
                
                # Try pattern with dash first: //path#rev - action
                match = re.match(r"^(.+?)#(\d+)\s+-\s+(\w+)", line_clean)
                if not match:
                    # Try pattern without dash: //path#rev action
                    match = re.match(r"^(.+?)#(\d+)\s+(\w+)", line_clean)
                
                if match:
                    depot_path = match.group(1).strip()
                    revision = int(match.group(2))
                    action = match.group(3).strip()
                    
                    # Determine file type from extension
                    file_type = "unknown"
                    if depot_path.endswith(('.cpp', '.cxx', '.cc')):
                        file_type = "cpp"
                    elif depot_path.endswith('.h') or depot_path.endswith('.hpp'):
                        file_type = "header"
                    
                    files.append(PerforceFile(
                        depot_path=depot_path,
                        action=action,
                        file_type=file_type,
                        revision=revision
                    ))
        
        description = '\n'.join(description_lines)
        
        # Parse date
        date = datetime.now()
        if date_str:
            try:
                date = datetime.strptime(date_str, "%Y/%m/%d %H:%M:%S")
            except ValueError:
                pass
        
        return PerforceChange(
            changelist=changelist,
            description=description,
            author=author,
            date=date,
            files=files,
            status=status
        )
    
    def get_diff(self, changelist: int, file_path: Optional[str] = None) -> str:
        """
        Get the diff for a changelist.
        Works with both pending and submitted changelists.
        
        Args:
            changelist: The changelist number (can be pending or submitted)
            file_path: Optional specific file path
            
        Returns:
            Diff output as string
        """
        # First, check if changelist is pending or submitted
        change = self.get_change(changelist)
        is_pending = change and change.status == "pending"
        
        if file_path:
            if is_pending:
                # For pending changelists, use p4 diff with changelist number
                returncode, stdout, stderr = self._run_p4_command([
                    "diff",
                    "-du",
                    f"{file_path}@{changelist}"
                ])
            else:
                # For submitted changelists, use diff2 to compare revisions
                returncode, stdout, stderr = self._run_p4_command([
                    "diff2",
                    f"{file_path}@{(changelist-1)}",
                    f"{file_path}@{changelist}"
                ])
        else:
            # Get diff for entire changelist - p4 describe -du works for both pending and submitted
            returncode, stdout, stderr = self._run_p4_command([
                "describe",
                "-du",
                str(changelist)
            ])
        
        if returncode != 0:
            return ""
        
        return stdout
    
    def get_file_content(self, file_path: str, revision: Optional[int] = None) -> Optional[str]:
        """
        Get content of a file from Perforce.
        
        Args:
            file_path: Depot path to the file
            revision: Optional revision number
            
        Returns:
            File content or None if not found
        """
        command = ["print", file_path]
        if revision:
            command[1] = f"{file_path}#{revision}"
        
        returncode, stdout, stderr = self._run_p4_command(command)
        
        if returncode != 0:
            return None
        
        # Remove Perforce header lines (lines starting with //)
        lines = stdout.split('\n')
        content_lines = [line for line in lines if not line.startswith('//')]
        return '\n'.join(content_lines)
    
    def checkout_file(self, file_path: str, changelist: Optional[int] = None) -> Tuple[bool, str]:
        """
        Check out a file from Perforce (edit it).
        
        Args:
            file_path: Local file path to checkout
            changelist: Optional changelist number to add the file to
            
        Returns:
            Tuple of (success, message)
        """
        if not os.path.exists(file_path):
            return False, f"File does not exist: {file_path}"
        
        command = ["edit"]
        if changelist:
            command.extend(["-c", str(changelist)])
        command.append(file_path)
        
        returncode, stdout, stderr = self._run_p4_command(command)
        
        if returncode == 0:
            return True, f"Checked out {file_path}"
        else:
            # Check if file is already opened (not an error)
            if "already opened" in stderr.lower() or "already opened" in stdout.lower():
                return True, f"File {file_path} is already opened"
            return False, f"Error checking out file: {stderr or stdout}"
    
    def add_file_to_changelist(self, file_path: str, changelist: Optional[int] = None) -> Tuple[bool, str]:
        """
        Add a file to Perforce and optionally assign it to a changelist.
        
        Args:
            file_path: Local file path to add
            changelist: Optional changelist number to add the file to
            
        Returns:
            Tuple of (success, message)
        """
        # Convert local path to workspace-relative path if needed
        # First, check if file exists
        if not os.path.exists(file_path):
            return False, f"File does not exist: {file_path}"
        
        command = ["add"]
        if changelist:
            command.extend(["-c", str(changelist)])
        command.append(file_path)
        
        returncode, stdout, stderr = self._run_p4_command(command)
        
        if returncode == 0:
            return True, f"Added {file_path} to Perforce"
        else:
            # Check if file is already opened (not an error)
            if "already opened" in stderr.lower() or "already opened" in stdout.lower():
                return True, f"File {file_path} is already in Perforce"
            return False, f"Error adding file: {stderr or stdout}"
    
    def create_changelist(self, description: str) -> Optional[int]:
        """
        Create a new pending changelist.
        
        Args:
            description: Changelist description
            
        Returns:
            Changelist number or None if failed
        """
        # Get the changelist template
        returncode, stdout, stderr = self._run_p4_command(["change", "-o"])
        
        if returncode != 0:
            return None
        
        # Modify the changelist spec to add description
        spec_lines = stdout.split('\n')
        new_spec = []
        in_description = False
        
        for line in spec_lines:
            if line.startswith('Description:'):
                new_spec.append(line)
                new_spec.append(f'\t{description}')
                in_description = True
            elif in_description and line.strip() == '':
                # End of description section
                new_spec.append(line)
                in_description = False
            elif not in_description:
                new_spec.append(line)
        
        # Create changelist by piping the spec
        import subprocess as sp
        try:
            process = sp.Popen(
                [self.p4_command, "change", "-i"],
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                stderr=sp.PIPE,
                text=True,
                cwd=os.getcwd()
            )
            stdout, stderr = process.communicate(input='\n'.join(new_spec))
            
            if process.returncode == 0:
                # Parse changelist number from output
                # Output format: "Change 123456 created."
                match = re.search(r'Change (\d+)', stdout)
                if match:
                    return int(match.group(1))
        except Exception as e:
            return None
        
        return None

