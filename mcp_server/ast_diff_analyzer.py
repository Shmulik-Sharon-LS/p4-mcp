"""
AST-based diff analyzer for semantic code change detection.

Uses enhanced pattern matching with structure ready for tree-sitter AST integration.
"""

import re
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict


@dataclass
class ASTChange:
    """Represents a semantic AST change."""
    change_type: str  # added, removed, modified
    node_type: str  # function, condition, expression, return, variable
    before_code: str
    after_code: str
    function_context: Optional[str] = None
    line_number: Optional[int] = None
    semantic_meaning: Optional[str] = None


@dataclass
class ControlFlowChange:
    """Represents a control flow change."""
    function_name: str
    change_type: str  # branch_added, branch_removed, condition_modified
    before_condition: Optional[str] = None
    after_condition: Optional[str] = None
    impact: Optional[str] = None


@dataclass
class ExpressionChange:
    """Represents an expression change."""
    function_name: str
    expression_type: str  # condition, return, assignment, call
    before_expression: str
    after_expression: str
    semantic_diff: Optional[str] = None


class ASTDiffAnalyzer:
    """
    Analyzes code diffs using enhanced pattern matching.
    Structure ready for tree-sitter AST integration.
    """
    
    def __init__(self):
        """Initialize the AST diff analyzer."""
        self.function_patterns = [
            r'(\w+)\s*::\s*(\w+)\s*\([^)]*\)',
            r'(?:static\s+)?(?:inline\s+)?(?:const\s+)?[\w:&<>*,\s]+\s+(\w+)\s*\([^)]*\)',
        ]
    
    def parse_code_to_ast(self, code: str) -> Dict:
        """
        Parse code to AST structure.
        Currently uses enhanced pattern matching; can be replaced with tree-sitter.
        
        Args:
            code: Source code string
            
        Returns:
            Dictionary representing AST structure
        """
        # Enhanced pattern-based parsing
        ast = {
            'functions': self._extract_functions(code),
            'conditions': self._extract_conditions(code),
            'expressions': self._extract_expressions(code),
        }
        return ast
    
    def compare_asts(self, before_ast: Dict, after_ast: Dict) -> List[ASTChange]:
        """
        Compare two ASTs and return semantic changes.
        
        Args:
            before_ast: AST from before code
            after_ast: AST from after code
            
        Returns:
            List of ASTChange objects
        """
        changes = []
        
        # Compare functions
        before_funcs = {f['name']: f for f in before_ast.get('functions', [])}
        after_funcs = {f['name']: f for f in after_ast.get('functions', [])}
        
        # Added functions
        for name, func in after_funcs.items():
            if name not in before_funcs:
                changes.append(ASTChange(
                    change_type='added',
                    node_type='function',
                    before_code='',
                    after_code=func.get('signature', ''),
                    function_context=name,
                    semantic_meaning=f"New function {name} added"
                ))
        
        # Removed functions
        for name, func in before_funcs.items():
            if name not in after_funcs:
                changes.append(ASTChange(
                    change_type='removed',
                    node_type='function',
                    before_code=func.get('signature', ''),
                    after_code='',
                    function_context=name,
                    semantic_meaning=f"Function {name} removed"
                ))
        
        # Modified functions
        for name in before_funcs.keys() & after_funcs.keys():
            before_func = before_funcs[name]
            after_func = after_funcs[name]
            
            if before_func.get('signature') != after_func.get('signature'):
                changes.append(ASTChange(
                    change_type='modified',
                    node_type='function',
                    before_code=before_func.get('signature', ''),
                    after_code=after_func.get('signature', ''),
                    function_context=name,
                    semantic_meaning=f"Function {name} signature modified"
                ))
        
        # Compare conditions
        before_conds = before_ast.get('conditions', [])
        after_conds = after_ast.get('conditions', [])
        
        # Simple comparison - in real AST, would match by position/context
        if len(before_conds) != len(after_conds) or \
           any(bc != ac for bc, ac in zip(before_conds, after_conds)):
            # Find specific condition changes
            for i, (bc, ac) in enumerate(zip(before_conds[:5], after_conds[:5])):
                if bc != ac:
                    changes.append(ASTChange(
                        change_type='modified',
                        node_type='condition',
                        before_code=bc.get('condition', ''),
                        after_code=ac.get('condition', ''),
                        function_context=bc.get('function', ''),
                        semantic_meaning=self._analyze_condition_semantic(bc.get('condition', ''), ac.get('condition', ''))
                    ))
        
        return changes
    
    def extract_control_flow_changes(self, diff: str) -> List[ControlFlowChange]:
        """
        Extract control flow changes from diff.
        
        Args:
            diff: Unified diff string
            
        Returns:
            List of ControlFlowChange objects
        """
        changes = []
        lines = diff.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Look for condition changes
            if line.startswith('-') and not line.startswith('--'):
                removed = line[1:].strip()
                # Check if next line is added condition
                if i + 1 < len(lines) and lines[i + 1].startswith('+') and not lines[i + 1].startswith('++'):
                    added = lines[i + 1][1:].strip()
                    
                    # Extract function context
                    func_context = self._find_function_context(lines, i)
                    
                    # Analyze condition change
                    before_cond = self._extract_condition_from_line(removed)
                    after_cond = self._extract_condition_from_line(added)
                    
                    if before_cond and after_cond:
                        changes.append(ControlFlowChange(
                            function_name=func_context or 'Unknown',
                            change_type='condition_modified',
                            before_condition=before_cond,
                            after_condition=after_cond,
                            impact=self._analyze_condition_impact(before_cond, after_cond)
                        ))
            
            i += 1
        
        return changes
    
    def detect_expression_changes(self, diff: str) -> List[ExpressionChange]:
        """
        Detect expression changes in diff.
        
        Args:
            diff: Unified diff string
            
        Returns:
            List of ExpressionChange objects
        """
        changes = []
        lines = diff.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i]
            
            # Look for expression changes (removed + added)
            if line.startswith('-') and not line.startswith('--'):
                removed = line[1:].strip()
                
                # Check if next line is added
                if i + 1 < len(lines) and lines[i + 1].startswith('+') and not lines[i + 1].startswith('++'):
                    added = lines[i + 1][1:].strip()
                    
                    # Extract function context
                    func_context = self._find_function_context(lines, i)
                    
                    # Determine expression type
                    expr_type = self._determine_expression_type(removed, added)
                    
                    if expr_type:
                        changes.append(ExpressionChange(
                            function_name=func_context or 'Unknown',
                            expression_type=expr_type,
                            before_expression=removed,
                            after_expression=added,
                            semantic_diff=self._analyze_expression_semantic(removed, added)
                        ))
            
            i += 1
        
        return changes
    
    def _extract_functions(self, code: str) -> List[Dict]:
        """Extract function information from code."""
        functions = []
        
        for pattern in self.function_patterns:
            matches = re.finditer(pattern, code)
            for match in matches:
                if len(match.groups()) >= 2:
                    class_name = match.group(1) if '::' in match.group(0) else None
                    func_name = match.group(2) if len(match.groups()) >= 2 else match.group(1)
                    
                    functions.append({
                        'name': func_name,
                        'class': class_name,
                        'signature': match.group(0),
                        'full_name': f"{class_name}::{func_name}" if class_name else func_name
                    })
        
        return functions
    
    def _extract_conditions(self, code: str) -> List[Dict]:
        """Extract condition information from code."""
        conditions = []
        condition_patterns = [
            r'if\s*\(([^)]+)\)',
            r'while\s*\(([^)]+)\)',
            r'for\s*\([^;]*;\s*([^;]+);',
        ]
        
        lines = code.split('\n')
        current_function = None
        
        for i, line in enumerate(lines):
            # Track current function
            for pattern in self.function_patterns:
                match = re.search(pattern, line)
                if match:
                    if len(match.groups()) >= 2:
                        current_function = match.group(2) if len(match.groups()) >= 2 else match.group(1)
                    break
            
            # Extract conditions
            for pattern in condition_patterns:
                match = re.search(pattern, line)
                if match:
                    conditions.append({
                        'condition': match.group(1).strip(),
                        'line': i + 1,
                        'function': current_function or 'Unknown'
                    })
        
        return conditions
    
    def _extract_expressions(self, code: str) -> List[Dict]:
        """Extract expression information from code."""
        expressions = []
        
        # Extract return statements
        return_pattern = r'return\s+([^;]+);'
        matches = re.finditer(return_pattern, code)
        for match in matches:
            expressions.append({
                'type': 'return',
                'expression': match.group(1).strip()
            })
        
        return expressions
    
    def _find_function_context(self, lines: List[str], line_index: int) -> Optional[str]:
        """Find the function context for a given line."""
        # Look backwards for function definition
        for i in range(line_index, max(0, line_index - 50), -1):
            line = lines[i]
            for pattern in self.function_patterns:
                match = re.search(pattern, line)
                if match:
                    if len(match.groups()) >= 2:
                        return match.group(2) if len(match.groups()) >= 2 else match.group(1)
        return None
    
    def _extract_condition_from_line(self, line: str) -> Optional[str]:
        """Extract condition from a line."""
        condition_patterns = [
            r'if\s*\(([^)]+)\)',
            r'while\s*\(([^)]+)\)',
            r'for\s*\([^;]*;\s*([^;]+);',
        ]
        
        for pattern in condition_patterns:
            match = re.search(pattern, line)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _determine_expression_type(self, before: str, after: str) -> Optional[str]:
        """Determine the type of expression change."""
        if 'return' in before or 'return' in after:
            return 'return'
        if 'if' in before or 'if' in after:
            return 'condition'
        if '=' in before or '=' in after:
            return 'assignment'
        if '(' in before and ')' in before:
            return 'call'
        return 'expression'
    
    def _analyze_condition_semantic(self, before: str, after: str) -> str:
        """Analyze semantic meaning of condition change."""
        before_lower = before.lower()
        after_lower = after.lower()
        
        # IsEmpty -> HasDate
        if 'isempty' in before_lower and 'hasdate' in after_lower:
            return "Validation changed from empty check to date validation"
        
        # Null check changes
        if 'null' in before_lower or 'null' in after_lower:
            return "Null checking logic modified"
        
        # Comparison changes
        if '==' in before and '!=' in after or '!=' in before and '==' in after:
            return "Comparison logic inverted"
        
        return "Condition logic modified"
    
    def _analyze_condition_impact(self, before: str, after: str) -> str:
        """Analyze impact of condition change."""
        semantic = self._analyze_condition_semantic(before, after)
        
        if 'validation' in semantic.lower():
            return "Affects data validation and error handling"
        if 'null' in semantic.lower():
            return "Affects null value handling"
        if 'comparison' in semantic.lower():
            return "Affects comparison logic and filtering"
        
        return "Affects control flow and behavior"
    
    def _analyze_expression_semantic(self, before: str, after: str) -> str:
        """Analyze semantic meaning of expression change."""
        before_lower = before.lower()
        after_lower = after.lower()
        
        # Method call changes
        if '.IsEmpty()' in before and '.HasDate()' in after:
            return "Changed from empty check to date validation"
        
        if '.Save()' in after or '.Store()' in after:
            return "Added data persistence"
        
        if 'FilterOut' in after:
            return "Added filtering logic"
        
        return "Expression logic modified"

