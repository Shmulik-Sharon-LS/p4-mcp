"""
Advanced code analysis for behavioral change detection.

Uses sophisticated pattern matching and code structure analysis
to detect behavioral changes in C++ code.
"""

import re
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass


@dataclass
class FunctionSignature:
    """Represents a function signature."""
    name: str
    return_type: str
    parameters: List[str]
    is_static: bool = False
    is_const: bool = False
    class_name: Optional[str] = None


@dataclass
class CodeChange:
    """Represents a specific code change."""
    change_type: str  # 'added', 'removed', 'modified'
    element_type: str  # 'function', 'class', 'variable', 'condition', 'return'
    element_name: str
    context: str
    line_number: Optional[int] = None


class AdvancedCodeAnalyzer:
    """Advanced analyzer for detecting behavioral changes in code."""
    
    def __init__(self):
        """Initialize the analyzer."""
        self.function_patterns = [
            # Member functions: ClassName::FunctionName(...)
            r'(\w+)\s*::\s*(\w+)\s*\(([^)]*)\)',
            # Static functions: static ReturnType FunctionName(...)
            r'static\s+[\w:&<>*,\s]+\s+(\w+)\s*\(([^)]*)\)',
            # Regular functions: ReturnType FunctionName(...)
            r'(?:^|\s)(?:inline\s+)?(?:static\s+)?(?:const\s+)?(?:virtual\s+)?[\w:&<>*,\s]+\s+(\w+)\s*\(([^)]*)\)',
        ]
        
        self.condition_patterns = [
            r'if\s*\(([^)]+)\)',
            r'while\s*\(([^)]+)\)',
            r'for\s*\([^;]*;\s*([^;]+);',
            r'switch\s*\(([^)]+)\)',
        ]
        
        self.return_patterns = [
            r'return\s+([^;]+);',
            r'return\s*;',
        ]
    
    def analyze_diff(self, diff: str) -> List[CodeChange]:
        """
        Analyze diff and extract structured code changes.
        
        Args:
            diff: Unified diff string
            
        Returns:
            List of CodeChange objects
        """
        changes = []
        lines = diff.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Skip diff headers
            if line.startswith('+++') or line.startswith('---') or line.startswith('@@'):
                i += 1
                continue
            
            # Analyze removed lines
            if line.startswith('-') and not line.startswith('--'):
                removed_line = line[1:].strip()
                change = self._analyze_line(removed_line, 'removed', i)
                if change:
                    changes.append(change)
            
            # Analyze added lines
            elif line.startswith('+') and not line.startswith('++'):
                added_line = line[1:].strip()
                change = self._analyze_line(added_line, 'added', i)
                if change:
                    changes.append(change)
            
            # Analyze modified lines (removed followed by added)
            elif i > 0 and i < len(lines) - 1:
                prev_line = lines[i-1] if i > 0 else ""
                next_line = lines[i+1] if i < len(lines) - 1 else ""
                
                if (prev_line.startswith('-') and next_line.startswith('+') and
                    not prev_line.startswith('--') and not next_line.startswith('++')):
                    removed = prev_line[1:].strip()
                    added = next_line[1:].strip()
                    
                    change = self._analyze_modification(removed, added, i)
                    if change:
                        changes.append(change)
            
            i += 1
        
        return changes
    
    def _analyze_line(self, line: str, change_type: str, line_num: int) -> Optional[CodeChange]:
        """Analyze a single line for changes."""
        # Check for function definitions
        for pattern in self.function_patterns:
            match = re.search(pattern, line)
            if match:
                func_name = match.group(2) if len(match.groups()) >= 2 else match.group(1)
                if self._is_valid_function_name(func_name):
                    return CodeChange(
                        change_type=change_type,
                        element_type='function',
                        element_name=func_name,
                        context=line[:100],  # First 100 chars
                        line_number=line_num
                    )
        
        # Check for condition changes
        for pattern in self.condition_patterns:
            match = re.search(pattern, line)
            if match:
                condition = match.group(1)
                return CodeChange(
                    change_type=change_type,
                    element_type='condition',
                    element_name=condition[:50],
                    context=line[:100],
                    line_number=line_num
                )
        
        # Check for return statement changes
        for pattern in self.return_patterns:
            if re.search(pattern, line):
                return CodeChange(
                    change_type=change_type,
                    element_type='return',
                    element_name='return_statement',
                    context=line[:100],
                    line_number=line_num
                )
        
        return None
    
    def _analyze_modification(self, removed: str, added: str, line_num: int) -> Optional[CodeChange]:
        """Analyze a modified line (removed + added)."""
        # Extract function signatures
        removed_func = self._extract_function_signature(removed)
        added_func = self._extract_function_signature(added)
        
        if removed_func and added_func:
            if removed_func.name == added_func.name:
                # Function signature modified
                if removed_func.parameters != added_func.parameters:
                    return CodeChange(
                        change_type='modified',
                        element_type='function',
                        element_name=added_func.name,
                        context=f"Parameters changed: {removed_func.parameters} -> {added_func.parameters}",
                        line_number=line_num
                    )
        
        # Check for condition modifications
        removed_cond = self._extract_condition(removed)
        added_cond = self._extract_condition(added)
        
        if removed_cond and added_cond and removed_cond != added_cond:
            return CodeChange(
                change_type='modified',
                element_type='condition',
                element_name='conditional_logic',
                context=f"Condition changed: {removed_cond} -> {added_cond}",
                line_number=line_num
            )
        
        return None
    
    def _extract_function_signature(self, line: str) -> Optional[FunctionSignature]:
        """Extract function signature from a line."""
        for pattern in self.function_patterns:
            match = re.search(pattern, line)
            if match:
                groups = match.groups()
                if len(groups) >= 2:
                    class_name = groups[0] if '::' in line else None
                    func_name = groups[1] if len(groups) >= 2 else groups[0]
                    params = groups[2] if len(groups) >= 3 else ""
                    
                    if self._is_valid_function_name(func_name):
                        return FunctionSignature(
                            name=func_name,
                            return_type='',  # Would need more parsing
                            parameters=self._parse_parameters(params),
                            class_name=class_name
                        )
        return None
    
    def _extract_condition(self, line: str) -> Optional[str]:
        """Extract condition from a line."""
        for pattern in self.condition_patterns:
            match = re.search(pattern, line)
            if match:
                return match.group(1).strip()
        return None
    
    def _parse_parameters(self, params_str: str) -> List[str]:
        """Parse function parameters."""
        if not params_str or params_str.strip() == 'void':
            return []
        
        # Simple parameter parsing (handles basic cases)
        params = []
        depth = 0
        current = ""
        
        for char in params_str:
            if char == '<':
                depth += 1
            elif char == '>':
                depth -= 1
            elif char == ',' and depth == 0:
                if current.strip():
                    params.append(current.strip())
                current = ""
                continue
            current += char
        
        if current.strip():
            params.append(current.strip())
        
        return params
    
    def _is_valid_function_name(self, name: str) -> bool:
        """Check if a name is a valid function name (not a keyword)."""
        keywords = {
            'if', 'for', 'while', 'switch', 'catch', 'try', 'else',
            'return', 'new', 'delete', 'class', 'struct', 'enum',
            'public', 'private', 'protected', 'virtual', 'static',
            'const', 'inline', 'operator', 'template', 'typename'
        }
        return name and name not in keywords and not name.startswith('~')
    
    def detect_behavioral_changes(self, diff: str, files: List, description: str = "", 
                                  jira_info: Dict = None) -> List[Tuple[str, str, str]]:
        """
        Detect behavioral changes from code analysis.
        
        Args:
            diff: Unified diff string
            files: List of changed files
            description: Changelist description
            jira_info: Jira issue information
            
        Returns:
            List of tuples: (aspect, before_behavior, after_behavior)
        """
        behavioral_changes = []
        changes = self.analyze_diff(diff)
        
        # Group changes by type
        function_changes = [c for c in changes if c.element_type == 'function']
        condition_changes = [c for c in changes if c.element_type == 'condition']
        return_changes = [c for c in changes if c.element_type == 'return']
        
        # Analyze function additions
        added_functions = [c for c in function_changes if c.change_type == 'added']
        removed_functions = [c for c in function_changes if c.change_type == 'removed']
        modified_functions = [c for c in function_changes if c.change_type == 'modified']
        
        # Detect new functionality
        if added_functions:
            func_names = [f.element_name for f in added_functions]
            behavioral_changes.append((
                "New Functionality",
                "Previous implementation did not include these functions",
                f"Added new functions: {', '.join(func_names[:5])}" + 
                (f" and {len(func_names) - 5} more" if len(func_names) > 5 else "")
            ))
        
        # Detect removed functionality
        if removed_functions:
            func_names = [f.element_name for f in removed_functions]
            behavioral_changes.append((
                "Removed Functionality",
                f"Functions {', '.join(func_names[:3])} were available",
                "These functions have been removed or refactored"
            ))
        
        # Detect function signature changes
        for mod_func in modified_functions:
            if 'Parameters changed' in mod_func.context:
                behavioral_changes.append((
                    f"Function Interface Change: {mod_func.element_name}",
                    f"Function {mod_func.element_name} had different parameters",
                    f"Function {mod_func.element_name} now accepts different parameters: {mod_func.context}"
                ))
        
        # Analyze condition logic changes
        condition_additions = [c for c in condition_changes if c.change_type == 'added']
        condition_modifications = [c for c in condition_changes if c.change_type == 'modified']
        
        if condition_additions or condition_modifications:
            behavioral_changes.append((
                "Conditional Logic Changes",
                "Previous conditional logic may have handled cases differently",
                "Conditional logic has been updated, potentially changing control flow and behavior"
            ))
        
        # Analyze return value changes
        if return_changes:
            added_returns = [c for c in return_changes if c.change_type == 'added']
            removed_returns = [c for c in return_changes if c.change_type == 'removed']
            
            if added_returns:
                behavioral_changes.append((
                    "Return Value Handling",
                    "Function may not have returned values in all cases",
                    "Function now returns explicit values, improving predictability"
                ))
            elif removed_returns:
                behavioral_changes.append((
                    "Return Value Handling",
                    "Function returned values that may no longer be needed",
                    "Return value handling has been simplified or refactored"
                ))
        
        # Detect validation improvements
        validation_changes = self._detect_validation_improvements(diff, changes)
        behavioral_changes.extend(validation_changes)
        
        # Detect filtering changes
        filtering_changes = self._detect_filtering_changes(diff, changes)
        behavioral_changes.extend(filtering_changes)
        
        # Detect data persistence changes
        persistence_changes = self._detect_persistence_changes(diff, changes, description, jira_info)
        behavioral_changes.extend(persistence_changes)
        
        return behavioral_changes
    
    def _detect_validation_improvements(self, diff: str, changes: List[CodeChange]) -> List[Tuple[str, str, str]]:
        """Detect validation logic improvements."""
        improvements = []
        diff_lower = diff.lower()
        
        # Check for IsEmpty -> HasDate replacement
        if re.search(r'-\s*.*\.IsEmpty\(\)|-\s*.*IsEmpty\(', diff):
            if re.search(r'\+\s*.*\.HasDate\(\)|\+\s*.*HasDate\(', diff):
                improvements.append((
                    "Date/Time Validation Improvement",
                    "Used generic IsEmpty() validation which may incorrectly handle date/time fields",
                    "Now uses HasDate() for accurate date/time validation, ensuring proper handling"
                ))
        
        # Check for validation method additions
        validation_methods = ['HasDate', 'IsValid', 'Validate', 'Check']
        for method in validation_methods:
            if re.search(rf'\+\s*.*\.{method}\(', diff, re.IGNORECASE):
                improvements.append((
                    f"Enhanced Validation: {method}",
                    "Previous validation may have been insufficient",
                    f"Added {method} validation to improve data integrity checks"
                ))
                break
        
        return improvements
    
    def _detect_filtering_changes(self, diff: str, changes: List[CodeChange]) -> List[Tuple[str, str, str]]:
        """Detect filtering-related behavioral changes."""
        filtering_changes = []
        diff_lower = diff.lower()
        
        # Check for filter function additions
        filter_functions = [
            'FilterOutSharedRemovedByUser',
            'FilterSharedList',
            'FilterByUser',
            'FilterRemoved'
        ]
        
        for func in filter_functions:
            if func in diff:
                # Check if it's a new function (added)
                if re.search(rf'\+\s*(?:static\s+)?.*{func}\s*\(', diff):
                    filtering_changes.append((
                        f"New Filtering: {func}",
                        "Items were not filtered based on user context or removal status",
                        f"New filtering function {func} now filters items based on user context and removal status"
                    ))
                    break
        
        # Check for inUse parameter additions
        if re.search(r'\+\s*.*\([^)]*inUse|inUse\s*[,)]', diff, re.IGNORECASE):
            filtering_changes.append((
                "Filtering Parameter Enhancement",
                "Functions did not support filtering by usage status",
                "Functions now accept 'inUse' parameter to filter items by their usage status"
            ))
        
        return filtering_changes
    
    def _detect_persistence_changes(self, diff: str, changes: List[CodeChange], 
                                    description: str, jira_info: Dict) -> List[Tuple[str, str, str]]:
        """Detect data persistence-related changes."""
        persistence_changes = []
        diff_lower = diff.lower()
        desc_lower = (description or "").lower()
        
        # Check for save/store operations
        save_patterns = [
            r'\+\s*.*\.Save\(\)',
            r'\+\s*.*\.Store\(\)',
            r'\+\s*.*\.Persist\(\)',
            r'\+\s*.*\.Update\(\)',
        ]
        
        for pattern in save_patterns:
            if re.search(pattern, diff, re.IGNORECASE):
                # Check context from Jira or description
                if 'sample' in desc_lower and 'description' in desc_lower:
                    persistence_changes.append((
                        "Sample Description Persistence",
                        "Sample description was not being saved to the order",
                        "Sample description is now properly saved and persisted to the order database"
                    ))
                    break
                elif 'save' in desc_lower or 'not saved' in desc_lower:
                    persistence_changes.append((
                        "Data Persistence Fix",
                        "Data was not being saved correctly",
                        "Data persistence has been fixed, ensuring data is saved properly"
                    ))
                    break
        
        return persistence_changes

