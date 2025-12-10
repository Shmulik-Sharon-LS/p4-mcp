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
    
    def get_change(self, changelist: int, use_structured: bool = True) -> Optional[PerforceChange]:
        """
        Get details of a Perforce changelist.
        Works with both pending and submitted changelists.
        
        Args:
            changelist: The changelist number (can be pending or submitted)
            use_structured: If True, use -ztag for structured output (more reliable)
            
        Returns:
            PerforceChange object or None if not found
        """
        if use_structured:
            # Try structured output first (more reliable)
            change = self._get_change_structured(changelist)
            if change:
                return change
        
        # Fallback to text parsing
        returncode, stdout, stderr = self._run_p4_command(["describe", str(changelist)])
        
        if returncode != 0:
            return None
        
        return self._parse_describe_output(stdout, changelist)
    
    def _get_change_structured(self, changelist: int) -> Optional[PerforceChange]:
        """
        Get changelist details using structured output (-ztag).
        This is more reliable than parsing text output.
        
        Args:
            changelist: The changelist number
            
        Returns:
            PerforceChange object or None if not found
        """
        returncode, stdout, stderr = self._run_p4_command(["-ztag", "describe", str(changelist)])
        
        if returncode != 0:
            return None
        
        # Parse structured output
        # Format: key: value pairs, with ... indicating continuation
        lines = stdout.split('\n')
        data = {}
        current_key = None
        current_value = []
        
        for line in lines:
            if not line.strip():
                continue
            
            # Check if this is a new key (doesn't start with ...)
            if not line.startswith('...'):
                # Save previous key-value if exists
                if current_key:
                    data[current_key] = '\n'.join(current_value).strip()
                
                # Parse new key-value pair
                if ':' in line:
                    key, value = line.split(':', 1)
                    current_key = key.strip()
                    current_value = [value.strip()] if value.strip() else []
                else:
                    current_key = None
                    current_value = []
            else:
                # Continuation of previous value
                if current_key:
                    value_part = line[3:].strip()  # Remove '...' prefix
                    current_value.append(value_part)
        
        # Save last key-value
        if current_key:
            data[current_key] = '\n'.join(current_value).strip()
        
        # Extract changelist info
        if not data:
            return None
        
        # Parse description (may be in 'desc' or 'Description')
        description = data.get('desc', '') or data.get('Description', '')
        
        # Parse author
        author = data.get('user', '') or data.get('Author', '')
        
        # Parse date
        date_str = data.get('time', '') or data.get('Date', '')
        date = datetime.now()
        if date_str:
            try:
                # Try Unix timestamp first
                if date_str.isdigit():
                    date = datetime.fromtimestamp(int(date_str))
                else:
                    # Try various date formats
                    for fmt in ["%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S"]:
                        try:
                            date = datetime.strptime(date_str, fmt)
                            break
                        except ValueError:
                            continue
            except (ValueError, OSError):
                pass
        
        # Parse status
        status = "submitted"
        if 'pending' in data.get('Status', '').lower() or 'pending' in data.get('status', '').lower():
            status = "pending"
        
        # Parse files - need to get from regular describe for file details
        # Structured output doesn't always include file details in same format
        files = []
        # Try to extract from structured output
        file_index = 0
        while True:
            depot_path_key = f'depotFile{file_index}'
            action_key = f'action{file_index}'
            rev_key = f'rev{file_index}'
            
            if depot_path_key not in data and action_key not in data:
                break
            
            depot_path = data.get(depot_path_key, '')
            action = data.get(action_key, 'edit')
            rev_str = data.get(rev_key, '0')
            
            if depot_path:
                try:
                    revision = int(rev_str) if rev_str.isdigit() else None
                except ValueError:
                    revision = None
                
                # Determine file type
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
            
            file_index += 1
        
        # If no files found in structured output, fall back to text parsing
        if not files:
            return None
        
        return PerforceChange(
            changelist=changelist,
            description=description,
            author=author,
            date=date,
            files=files,
            status=status
        )
    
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
    
    def get_file_before_after(self, file_path: str, changelist: int) -> Tuple[Optional[str], Optional[str]]:
        """
        Get file content before and after a changelist for better context understanding.
        
        Args:
            file_path: Depot path to the file
            changelist: The changelist number
            
        Returns:
            Tuple of (before_content, after_content) or (None, None) if not found
        """
        change = self.get_change(changelist)
        if not change:
            return None, None
        
        # Find the file in the change
        file_info = None
        for f in change.files:
            if f.depot_path == file_path:
                file_info = f
                break
        
        if not file_info:
            return None, None
        
        # Get after content (current revision)
        after_content = self.get_file_content(file_path, file_info.revision)
        
        # Get before content (previous revision)
        before_content = None
        if file_info.revision and file_info.revision > 1:
            # Can only get previous revision if current revision > 1
            before_content = self.get_file_content(file_path, file_info.revision - 1)
        
        return before_content, after_content
    
    def get_file_history(self, file_path: str, max_entries: int = 10) -> List[Dict]:
        """
        Get file history to understand context and related changes.
        
        Args:
            file_path: Depot path to the file
            max_entries: Maximum number of history entries to return
            
        Returns:
            List of dictionaries with history information
        """
        returncode, stdout, stderr = self._run_p4_command([
            "filelog",
            "-m", str(max_entries),
            file_path
        ])
        
        if returncode != 0:
            return []
        
        # Parse filelog output
        history = []
        lines = stdout.split('\n')
        current_entry = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # New revision entry: //depot/path#revision - change changelist
            if line.startswith('//') and '#' in line:
                if current_entry:
                    history.append(current_entry)
                
                # Parse: //path#rev - change changelist
                match = re.match(r'//[^#]+#(\d+)\s+-\s+change\s+(\d+)', line)
                if match:
                    current_entry = {
                        'revision': int(match.group(1)),
                        'changelist': int(match.group(2)),
                        'action': 'edit',
                        'date': None,
                        'user': None,
                        'description': ''
                    }
            
            # Action line: ... ... action (add/edit/delete)
            elif line.startswith('...') and current_entry:
                action_match = re.search(r'\.\.\.\s+\.\.\.\s+(\w+)', line)
                if action_match:
                    current_entry['action'] = action_match.group(1)
            
            # User and date: ... ... change changelist by user@client on date
            elif 'change' in line and 'by' in line and current_entry:
                user_match = re.search(r'by\s+([^@\s]+)', line)
                date_match = re.search(r'on\s+(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})', line)
                
                if user_match:
                    current_entry['user'] = user_match.group(1)
                if date_match:
                    try:
                        current_entry['date'] = datetime.strptime(date_match.group(1), "%Y/%m/%d %H:%M:%S")
                    except ValueError:
                        pass
        
        if current_entry:
            history.append(current_entry)
        
        return history
    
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
    
    def get_client_root(self) -> Optional[str]:
        """
        Get the Perforce client root directory.
        
        Returns:
            Client root path or None if not found
        """
        returncode, stdout, stderr = self._run_p4_command(["info"])
        
        if returncode != 0:
            return None
        
        # Parse client root from p4 info output
        # Format: "Client root: C:/p4space/SHMULIK"
        for line in stdout.split('\n'):
            if 'Client root:' in line or 'client root:' in line.lower():
                # Extract the path after "Client root:"
                parts = line.split(':', 1)
                if len(parts) == 2:
                    root_path = parts[1].strip()
                    # Normalize path separators for Windows
                    root_path = root_path.replace('/', os.sep)
                    return root_path
        
        return None
    
    def get_change_with_context(self, changelist: int) -> Dict:
        """
        Get changelist with enhanced context for better understanding.
        This is the recommended method for reading changes with full context.
        
        Args:
            changelist: The changelist number
            
        Returns:
            Dictionary with:
            - change: PerforceChange object
            - diff: Diff output
            - file_contexts: Dict mapping file paths to context info
            - related_changes: List of related changelists from file history
        """
        # Get basic change info
        change = self.get_change(changelist, use_structured=True)
        if not change:
            return {}
        
        # Get diff
        diff = self.get_diff(changelist)
        
        # Get enhanced context for each file
        file_contexts = {}
        related_changes = set()
        
        for file_info in change.files:
            file_path = file_info.depot_path
            
            # Get before/after content
            before_content, after_content = self.get_file_before_after(file_path, changelist)
            
            # Get file history for context
            history = self.get_file_history(file_path, max_entries=5)
            
            # Extract related changelists from history
            for entry in history:
                if entry.get('changelist') != changelist:
                    related_changes.add(entry['changelist'])
            
            file_contexts[file_path] = {
                'file_info': file_info,
                'before_content': before_content,
                'after_content': after_content,
                'history': history,
                'has_context': before_content is not None or after_content is not None
            }
        
        return {
            'change': change,
            'diff': diff,
            'file_contexts': file_contexts,
            'related_changes': sorted(list(related_changes), reverse=True)[:10]  # Top 10 most recent
        }

