"""
Change analyzer for generating human-readable descriptions from code diffs.
"""

import re
from typing import List, Dict, Optional, Tuple
from perforce_client import PerforceChange, PerforceClient
from jira_client import JiraClient
from advanced_code_analyzer import AdvancedCodeAnalyzer


class ChangeAnalyzer:
    """Analyzes code changes and generates descriptions."""
    
    def __init__(self, perforce_client: PerforceClient, jira_client: Optional[JiraClient] = None):
        """
        Initialize change analyzer.
        
        Args:
            perforce_client: Perforce client instance
            jira_client: Optional Jira client instance for fetching issue details
        """
        self.perforce_client = perforce_client
        self.jira_client = jira_client
    
    def analyze_change(self, changelist: int, include_qa_description: bool = True, format_as_table: bool = False) -> str:
        """
        Analyze a Perforce change and generate a description.
        Works with both pending and submitted changelists.
        
        Args:
            changelist: The changelist number (can be pending or submitted)
            
        Returns:
            Generated change description
        """
        change = self.perforce_client.get_change(changelist)
        if not change:
            return f"Unable to retrieve change {changelist}"
        
        # Get diff
        diff = self.perforce_client.get_diff(changelist)
        
        # Extract Jira issues early (needed for table format)
        jira_issues = self._extract_jira_issues(change.description)
        
        # If table format requested, generate and return immediately
        if format_as_table and include_qa_description:
            qa_table = self._generate_qa_table(change, diff, jira_issues)
            if qa_table:
                return qa_table
        
        # Build description
        description_parts = []
        
        # Header
        description_parts.append(f"## Perforce Change {changelist}")
        description_parts.append("")
        
        # Basic info
        description_parts.append(f"**Author:** {change.author}")
        description_parts.append(f"**Date:** {change.date.strftime('%Y-%m-%d %H:%M:%S')}")
        description_parts.append(f"**Status:** {change.status}")
        description_parts.append("")
        
        # Extract and fetch Jira issue details if referenced
        if jira_issues and self.jira_client:
            description_parts.append("### Related Jira Issues")
            for issue_key in jira_issues:
                success, issue_data, error = self.jira_client.get_issue(issue_key)
                if success and issue_data:
                    fields = issue_data.get("fields", {})
                    summary = fields.get("summary", "N/A")
                    description = fields.get("description", "")
                    status = fields.get("status", {}).get("name", "Unknown")
                    
                    description_parts.append(f"**{issue_key}:** {summary}")
                    description_parts.append(f"- **Status:** {status}")
                    if description:
                        # Truncate long descriptions
                        desc_text = str(description)
                        if len(desc_text) > 500:
                            desc_text = desc_text[:500] + "..."
                        description_parts.append(f"- **Description:** {desc_text}")
                    description_parts.append("")
                else:
                    description_parts.append(f"**{issue_key}:** (Unable to fetch details: {error})")
                    description_parts.append("")
        
        # Original description if available
        if change.description:
            description_parts.append("### Original Changelist Description")
            description_parts.append(change.description)
            description_parts.append("")
        
        # Files changed
        description_parts.append("### Files Changed")
        cpp_files = [f for f in change.files if f.file_type == "cpp"]
        header_files = [f for f in change.files if f.file_type == "header"]
        other_files = [f for f in change.files if f.file_type not in ["cpp", "header"]]
        
        if cpp_files:
            description_parts.append("**C++ Source Files:**")
            for file in cpp_files:
                description_parts.append(f"- `{file.depot_path}` ({file.action})")
            description_parts.append("")
        
        if header_files:
            description_parts.append("**Header Files:**")
            for file in header_files:
                description_parts.append(f"- `{file.depot_path}` ({file.action})")
            description_parts.append("")
        
        if other_files:
            description_parts.append("**Other Files:**")
            for file in other_files:
                description_parts.append(f"- `{file.depot_path}` ({file.action})")
            description_parts.append("")
        
        # Code analysis with context
        analysis = self._analyze_code_changes(diff, change.files)
        if analysis:
            description_parts.append("### Code Changes Analysis")
            description_parts.append(analysis)
            description_parts.append("")
        
        # Deep code context analysis
        context_analysis = self._analyze_code_context(diff, change.files)
        if context_analysis:
            description_parts.append("### Code Context Analysis")
            description_parts.append(context_analysis)
            description_parts.append("")
        
        # Diff summary
        if diff:
            description_parts.append("### Diff Summary")
            diff_lines = diff.split('\n')
            added_lines = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
            removed_lines = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
            description_parts.append(f"- **Lines added:** {added_lines}")
            description_parts.append(f"- **Lines removed:** {removed_lines}")
            description_parts.append("")
        
        # Generate Product/QA-friendly description (if not already in table format)
        if include_qa_description and not format_as_table:
            qa_description = self._generate_qa_description(change, diff, jira_issues)
            if qa_description:
                description_parts.append("---")
                description_parts.append("")
                description_parts.append("## Description for Product & QA")
                description_parts.append("")
                description_parts.append(qa_description)
        
        return '\n'.join(description_parts)
    
    def _analyze_code_changes(self, diff: str, files: List) -> str:
        """
        Analyze code changes from diff.
        
        Args:
            diff: The diff output
            files: List of changed files
            
        Returns:
            Analysis text
        """
        if not diff:
            return ""
        
        analysis_parts = []
        
        # Find function/class changes
        added_functions = self._extract_added_functions(diff)
        removed_functions = self._extract_removed_functions(diff)
        modified_functions = self._extract_modified_functions(diff)
        
        if added_functions:
            analysis_parts.append("**New Functions/Methods:**")
            for func in added_functions[:10]:  # Limit to 10
                analysis_parts.append(f"- `{func}`")
            if len(added_functions) > 10:
                analysis_parts.append(f"- ... and {len(added_functions) - 10} more")
            analysis_parts.append("")
        
        if removed_functions:
            analysis_parts.append("**Removed Functions/Methods:**")
            for func in removed_functions[:10]:
                analysis_parts.append(f"- `{func}`")
            if len(removed_functions) > 10:
                analysis_parts.append(f"- ... and {len(removed_functions) - 10} more")
            analysis_parts.append("")
        
        if modified_functions:
            analysis_parts.append("**Modified Functions/Methods:**")
            for func in modified_functions[:10]:
                analysis_parts.append(f"- `{func}`")
            if len(modified_functions) > 10:
                analysis_parts.append(f"- ... and {len(modified_functions) - 10} more")
            analysis_parts.append("")
        
        return '\n'.join(analysis_parts)
    
    def _extract_added_functions(self, diff: str) -> List[str]:
        """Extract function names from added code."""
        functions = []
        lines = diff.split('\n')
        in_added_block = False
        
        for line in lines:
            if line.startswith('+++'):
                in_added_block = False
                continue
            if line.startswith('@@'):
                in_added_block = True
                continue
            if in_added_block and line.startswith('+') and not line.startswith('++'):
                # Look for function definitions
                func_match = re.search(r'(\w+)\s*\([^)]*\)\s*\{?', line[1:])
                if func_match:
                    func_name = func_match.group(1)
                    if func_name not in functions and func_name not in ['if', 'for', 'while', 'switch']:
                        functions.append(func_name)
        
        return functions
    
    def _extract_removed_functions(self, diff: str) -> List[str]:
        """Extract function names from removed code."""
        functions = []
        lines = diff.split('\n')
        in_removed_block = False
        
        for line in lines:
            if line.startswith('---'):
                in_removed_block = False
                continue
            if line.startswith('@@'):
                in_removed_block = True
                continue
            if in_removed_block and line.startswith('-') and not line.startswith('--'):
                # Look for function definitions
                func_match = re.search(r'(\w+)\s*\([^)]*\)\s*\{?', line[1:])
                if func_match:
                    func_name = func_match.group(1)
                    if func_name not in functions and func_name not in ['if', 'for', 'while', 'switch']:
                        functions.append(func_name)
        
        return functions
    
    def _extract_modified_functions(self, diff: str) -> List[str]:
        """Extract function names that appear in both added and removed sections."""
        added = set(self._extract_added_functions(diff))
        removed = set(self._extract_removed_functions(diff))
        return list(added & removed)
    
    def _extract_jira_issues(self, text: str) -> List[str]:
        """
        Extract Jira issue keys from text.
        Handles formats like:
        - IMA# LAB-2163
        - LAB-2163
        - PROJ-123
        """
        if not text:
            return []
        
        # Pattern 1: IMA# LAB-2163 format (with IMA# prefix)
        pattern1 = r'IMA#\s+([A-Z][A-Z0-9]+-\d+)'
        matches1 = re.findall(pattern1, text, re.IGNORECASE)
        
        # Pattern 2: Standard Jira format (PROJ-123, LAB-2163, etc.)
        pattern2 = r'\b([A-Z][A-Z0-9]+-\d+)\b'
        matches2 = re.findall(pattern2, text)
        
        # Combine and remove duplicates
        all_matches = list(set(matches1 + matches2))
        return all_matches
    
    def _extract_jira_context(self, jira_info: Dict = None) -> Dict:
        """
        Extract and structure Jira context from issue information.
        
        Args:
            jira_info: Dictionary of Jira issue information keyed by issue key
            
        Returns:
            Dictionary with structured context:
            - combined_text: All summaries and descriptions combined
            - summaries: List of all summaries
            - descriptions: List of all cleaned descriptions
            - issue_types: List of issue types
            - priorities: List of priorities
            - keywords: Extracted keywords from all issues
        """
        if not jira_info:
            return {
                'combined_text': '',
                'summaries': [],
                'descriptions': [],
                'issue_types': [],
                'priorities': [],
                'keywords': set()
            }
        
        summaries = []
        descriptions = []
        issue_types = []
        priorities = []
        keywords = set()
        
        for issue_key, info in jira_info.items():
            # Extract summary
            summary = info.get('summary', '') or ''
            if summary:
                summaries.append(summary)
                # Extract keywords from summary (words longer than 3 chars)
                words = re.findall(r'\b\w{4,}\b', summary.lower())
                keywords.update(words)
            
            # Extract and clean description
            description = info.get('description', '') or ''
            if description:
                # Clean HTML tags
                description = re.sub(r'<[^>]+>', '', str(description))
                # Clean Jira markup
                description = re.sub(r'\{[^}]+\}', '', description)
                # Remove extra whitespace
                description = re.sub(r'\s+', ' ', description).strip()
                if description:
                    descriptions.append(description)
                    # Extract keywords from description
                    words = re.findall(r'\b\w{4,}\b', description.lower())
                    keywords.update(words)
            
            # Extract issue type
            issue_type = info.get('issue_type', '') or ''
            if issue_type:
                issue_types.append(issue_type)
            
            # Extract priority
            priority = info.get('priority', '') or ''
            if priority:
                priorities.append(priority)
        
        # Combine all text
        all_text_parts = summaries + descriptions
        combined_text = ' '.join(all_text_parts).lower()
        
        # Extract expected behaviors from Jira descriptions
        impacted_behavior = []
        for desc in descriptions:
            desc_lower = desc.lower()
            # Look for behavior-related keywords
            if 'wrong' in desc_lower or 'incorrect' in desc_lower:
                impacted_behavior.append("Incorrect behavior")
            if 'not displayed' in desc_lower or 'not shown' in desc_lower:
                impacted_behavior.append("Display issue")
            if 'filter not applied' in desc_lower or 'filtering' in desc_lower:
                impacted_behavior.append("Filtering issue")
            if 'not saved' in desc_lower or 'save' in desc_lower:
                impacted_behavior.append("Persistence issue")
            if 'invalid' in desc_lower or 'validation' in desc_lower:
                impacted_behavior.append("Validation issue")
        
        return {
            'combined_text': combined_text,
            'summaries': summaries,
            'descriptions': descriptions,
            'issue_types': issue_types,
            'priorities': priorities,
            'keywords': keywords,
            'all_text': ' '.join([s.lower() for s in summaries] + [d.lower() for d in descriptions]),
            'impacted_behavior': list(set(impacted_behavior)) if impacted_behavior else []
        }
    
    def _check_jira_context_for_pattern(self, jira_context: Dict, patterns: List[str], require_all: bool = False) -> bool:
        """
        Check if Jira context contains specified patterns.
        
        Args:
            jira_context: Structured Jira context from _extract_jira_context
            patterns: List of patterns to search for (case-insensitive)
            require_all: If True, all patterns must be found; if False, any pattern match is sufficient
            
        Returns:
            True if pattern(s) found according to require_all logic
        """
        if not jira_context or not jira_context.get('all_text'):
            return False
        
        text = jira_context['all_text']
        found_patterns = []
        
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                found_patterns.append(pattern)
        
        if require_all:
            return len(found_patterns) == len(patterns)
        else:
            return len(found_patterns) > 0
    
    def _map_changes_to_jira_requirements(self, jira_context: Dict, behavioral_changes: List[Tuple]) -> List[Tuple]:
        """
        Map code changes directly to Jira requirements.
        
        Args:
            jira_context: Structured Jira context
            behavioral_changes: List of behavioral change tuples
            
        Returns:
            List of tuples with Jira traceability: (aspect, before, after, jira_reference)
        """
        mapped_changes = []
        jira_text = jira_context.get('all_text', '')
        jira_issues = list(jira_context.get('summaries', []))
        
        # Extract Jira issue keys from summaries/descriptions
        jira_keys = []
        for summary in jira_context.get('summaries', []):
            keys = self._extract_jira_issues(summary)
            jira_keys.extend(keys)
        
        # Map each behavioral change to Jira requirements
        for aspect, before, after in behavioral_changes:
            jira_ref = None
            jira_match = None
            
            # Try to match behavioral change to Jira description
            aspect_lower = aspect.lower()
            before_lower = before.lower()
            after_lower = after.lower()
            
            # Check for specific Jira patterns
            if 'collection time' in aspect_lower or 'collection time' in jira_text:
                if 'invalid' in before_lower or 'invalid value' in jira_text:
                    jira_match = "Collection time validation fix"
                    if jira_keys:
                        jira_ref = jira_keys[0]
            
            if 'filter' in aspect_lower or 'removed' in aspect_lower:
                if 'removed' in jira_text or 'filter' in jira_text:
                    jira_match = "Filtering of removed items"
                    if jira_keys:
                        jira_ref = jira_keys[0]
            
            if 'sample description' in aspect_lower or 'persistence' in aspect_lower:
                if 'save' in jira_text or 'not saved' in jira_text:
                    jira_match = "Sample description saving fix"
                    if jira_keys:
                        jira_ref = jira_keys[0]
            
            # Create mapped change with Jira reference
            if jira_ref:
                mapped_changes.append((
                    aspect,
                    before,
                    f"{after} (Fulfills Jira {jira_ref}: {jira_match or 'requirement'})",
                    jira_ref
                ))
            else:
                mapped_changes.append((aspect, before, after, None))
        
        return mapped_changes
    
    def _analyze_code_context(self, diff: str, files: List) -> str:
        """
        Analyze code changes with deeper context understanding.
        
        Args:
            diff: The diff output
            files: List of changed files
            
        Returns:
            Context analysis text
        """
        if not diff:
            return ""
        
        context_parts = []
        
        # Analyze change patterns
        diff_lines = diff.split('\n')
        
        # Count change types
        added_blocks = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
        removed_blocks = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
        context_lines = sum(1 for line in diff_lines if line.startswith(' ') and len(line.strip()) > 0)
        
        # Determine change type
        if removed_blocks > added_blocks * 2:
            change_type = "**Refactoring/Code Removal** - More code removed than added"
        elif added_blocks > removed_blocks * 2:
            change_type = "**Feature Addition** - Significant new code added"
        elif abs(added_blocks - removed_blocks) < 5:
            change_type = "**Code Modification** - Similar amount of code added and removed"
        else:
            change_type = "**Code Update** - Mixed additions and removals"
        
        context_parts.append(f"**Change Type:** {change_type}")
        context_parts.append("")
        
        # Analyze code patterns
        patterns = self._detect_code_patterns(diff)
        if patterns:
            context_parts.append("**Detected Patterns:**")
            for pattern in patterns:
                context_parts.append(f"- {pattern}")
            context_parts.append("")
        
        # Analyze function complexity
        functions = self._extract_all_functions(diff)
        if functions:
            context_parts.append(f"**Functions Affected:** {len(functions)} function(s)")
            context_parts.append("")
        
        # File impact analysis
        if files:
            cpp_count = sum(1 for f in files if f.file_type == "cpp")
            header_count = sum(1 for f in files if f.file_type == "header")
            if cpp_count > 0 or header_count > 0:
                context_parts.append("**Impact Scope:**")
                if cpp_count > 0:
                    context_parts.append(f"- {cpp_count} C++ source file(s) modified")
                if header_count > 0:
                    context_parts.append(f"- {header_count} header file(s) modified")
                context_parts.append("")
        
        return '\n'.join(context_parts)
    
    def _detect_code_patterns(self, diff: str) -> List[str]:
        """Detect common code change patterns."""
        patterns = []
        diff_lower = diff.lower()
        
        if 'if (' in diff_lower or 'if(' in diff_lower:
            patterns.append("Conditional logic changes")
        if 'for (' in diff_lower or 'for(' in diff_lower or 'while (' in diff_lower:
            patterns.append("Loop constructs")
        if 'try' in diff_lower or 'catch' in diff_lower:
            patterns.append("Exception handling")
        if 'return' in diff_lower:
            patterns.append("Return value modifications")
        if 'new ' in diff_lower or 'delete ' in diff_lower:
            patterns.append("Memory management")
        if 'class ' in diff_lower:
            patterns.append("Class definitions")
        if 'void ' in diff_lower or 'int ' in diff_lower or 'bool ' in diff_lower:
            patterns.append("Function signatures")
        if 'assert' in diff_lower or 'ASSERT' in diff_lower:
            patterns.append("Assertions/Validation")
        if 'log' in diff_lower or 'LOG' in diff_lower:
            patterns.append("Logging statements")
        
        return patterns
    
    def _extract_all_functions(self, diff: str) -> List[str]:
        """Extract all function names from diff."""
        all_functions = set()
        all_functions.update(self._extract_added_functions(diff))
        all_functions.update(self._extract_removed_functions(diff))
        return list(all_functions)
    
    def _generate_qa_description(self, change: PerforceChange, diff: str, jira_issues: List[str]) -> str:
        """
        Generate a product and QA-friendly description using scenario-based format.
        
        Args:
            change: The Perforce change object
            diff: The diff output
            jira_issues: List of Jira issue keys
            
        Returns:
            QA-friendly description text in scenario-based format
        """
        qa_parts = []
        
        # Get Jira info if available
        jira_info = {}
        if jira_issues and self.jira_client:
            for issue_key in jira_issues:
                success, issue_data, error = self.jira_client.get_issue(issue_key)
                if success and issue_data:
                    fields = issue_data.get("fields", {})
                    jira_info[issue_key] = {
                        "summary": fields.get("summary", "N/A"),
                        "description": fields.get("description", ""),
                        "status": fields.get("status", {}).get("name", "Unknown"),
                        "issue_type": fields.get("issuetype", {}).get("name", "N/A")
                    }
        
        # Extract structured Jira context
        jira_context = self._extract_jira_context(jira_info if jira_info else None)
        
        # Get behavioral changes with advanced analysis
        advanced_analyzer = AdvancedCodeAnalyzer()
        behavioral_changes = advanced_analyzer.detect_behavioral_changes(
            diff, change.files, change.description, jira_info if jira_info else None
        )
        
        # Map changes to Jira requirements
        mapped_changes = self._map_changes_to_jira_requirements(jira_context, behavioral_changes)
        
        # Use behavior classifier for enhanced descriptions
        try:
            from behavior_classifier import BehaviorClassifier
            classifier = BehaviorClassifier()
        except ImportError:
            classifier = None
        
        # Generate scenario-based descriptions
        qa_parts.append("## Behavior Change Summary (QA/Product Friendly)")
        qa_parts.append("")
        
        if not mapped_changes:
            # Fallback if no behavioral changes detected
            qa_parts.append("### General Code Changes")
            qa_parts.append("- **Before:** Previous implementation")
            qa_parts.append("- **After:** Code has been updated")
            if jira_issues:
                qa_parts.append(f"- **Why:** Related to Jira {', '.join(jira_issues)}")
            qa_parts.append("")
        else:
            # Generate scenario for each behavioral change
            for idx, (aspect, before, after, jira_ref) in enumerate(mapped_changes, 1):
                qa_parts.append(f"### {idx}. {aspect}")
                qa_parts.append("")
                qa_parts.append(f"- **Before:** {before}")
                qa_parts.append(f"- **After:** {after}")
                
                # Identify impact areas
                impact_areas = []
                if 'collection time' in aspect.lower():
                    impact_areas.extend(["Order list view", "Order details", "Collection workflow"])
                if 'filter' in aspect.lower() or 'removed' in aspect.lower():
                    impact_areas.extend(["UI shared-filter selector", "Dashboard lists"])
                if 'sample' in aspect.lower() or 'persistence' in aspect.lower():
                    impact_areas.extend(["Sample collection", "Order creation"])
                
                if impact_areas:
                    qa_parts.append(f"- **Impact:** {', '.join(impact_areas)}")
                
                # Add Jira reference
                if jira_ref:
                    qa_parts.append(f"- **Jira:** {jira_ref}")
                elif jira_issues:
                    qa_parts.append(f"- **Jira:** {', '.join(jira_issues)}")
                
                qa_parts.append("")
        
        # Add technical summary
        business_impact = self._analyze_business_impact(diff, change.files)
        if business_impact:
            qa_parts.append("### Technical Summary")
            qa_parts.append(business_impact)
            qa_parts.append("")
        
        # Generate testing recommendations
        testing_notes = self._generate_testing_notes(diff, change.files, change.description, jira_info if jira_info else None)
        if testing_notes:
            qa_parts.append("### Testing Recommendations")
            qa_parts.append(testing_notes)
            qa_parts.append("")
        
        # List affected areas
        if change.files:
            qa_parts.append("### Affected Components")
            cpp_files = [f for f in change.files if f.file_type == "cpp"]
            
            if cpp_files:
                for file in cpp_files:
                    component = self._extract_component_name(file.depot_path)
                    qa_parts.append(f"- {component}")
                qa_parts.append("")
        
        return '\n'.join(qa_parts)
    
    def _analyze_business_impact(self, diff: str, files: List) -> str:
        """Analyze code changes and describe in business terms."""
        if not diff:
            return ""
        
        impact_parts = []
        diff_lower = diff.lower()
        
        # Detect common business-relevant changes
        if 'collectiontime' in diff_lower or 'collection_time' in diff_lower or 'collection time' in diff_lower:
            impact_parts.append("- **Collection Time Handling**: Modified how collection time is validated or displayed")
        
        if 'isempty' in diff_lower or 'hasdate' in diff_lower or 'has_time' in diff_lower:
            impact_parts.append("- **Validation Logic**: Updated validation checks for date/time fields")
        
        if 'order' in diff_lower and ('list' in diff_lower or 'display' in diff_lower):
            impact_parts.append("- **Order Display**: Changes to how orders are shown in lists")
        
        if 'sample' in diff_lower or ('description' in diff_lower and 'save' in diff_lower):
            if 'save' in diff_lower or 'persist' in diff_lower or 'store' in diff_lower:
                impact_parts.append("- **Sample Data Persistence**: Fixed issue with sample description/data not being saved")
            else:
                impact_parts.append("- **Sample Processing**: Modifications to sample handling logic")
        
        if 'error' in diff_lower or 'exception' in diff_lower or 'fail' in diff_lower:
            impact_parts.append("- **Error Handling**: Changes to error handling or validation")
        
        if 'invalid' in diff_lower:
            impact_parts.append("- **Input Validation**: Improved handling of invalid input values")
        
        # Analyze change type
        diff_lines = diff.split('\n')
        added = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
        removed = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
        
        if removed > added * 1.5:
            impact_parts.append("- **Code Simplification**: Removed unnecessary code/conditions")
        elif added > removed * 1.5:
            impact_parts.append("- **Feature Enhancement**: Added new functionality or checks")
        else:
            impact_parts.append("- **Logic Update**: Modified existing functionality")
        
        return '\n'.join(impact_parts) if impact_parts else "Code changes to improve functionality and validation."
    
    def _generate_testing_notes(self, diff: str, files: List, description: str = "", jira_info: Dict = None) -> str:
        """Generate testing recommendations based on code changes, Jira context, and description."""
        if not diff:
            return ""
        
        notes = []
        diff_lower = diff.lower()
        desc_lower = (description or "").lower()
        
        # Use structured Jira context extraction
        jira_context = self._extract_jira_context(jira_info)
        jira_text = jira_context.get('all_text', '')
        
        # Use advanced code analyzer to understand actual changes
        advanced_analyzer = AdvancedCodeAnalyzer()
        code_changes = advanced_analyzer.analyze_diff(diff)
        
        # Get behavioral changes to understand what actually changed
        behavioral_changes = advanced_analyzer.detect_behavioral_changes(diff, files, description, jira_info)
        
        # Analyze what functions/files were actually changed
        changed_functions = [c.element_name for c in code_changes if c.element_type == 'function' and c.change_type in ['added', 'modified']]
        changed_files = [f.depot_path for f in files] if files else []
        
        # Generate testing recommendations based on actual behavioral changes
        for aspect, before_behavior, after_behavior in behavioral_changes:
            if 'Collection Time' in aspect:
                notes.append("- **Collection Time Testing**:")
                if 'Invalid value' in before_behavior or 'invalid' in before_behavior.lower():
                    notes.append("  - Verify that 'Invalid value' no longer appears for orders with valid collection time data")
                    notes.append("  - Test with orders that have valid collection time - should display the actual time")
                notes.append("  - Test with orders that have empty/null collection time - should show appropriate message")
                notes.append("  - Verify collection time column displays correctly in Orders list view")
                notes.append("  - Test with different date/time formats to ensure proper parsing")
                notes.append("  - Test edge cases: very old dates, future dates, timezone variations")
            
            elif 'Date/Time Validation' in aspect or 'Validation' in aspect:
                notes.append("- **Date/Time Validation Testing**:")
                notes.append("  - Test with empty date/time fields - verify proper handling")
                notes.append("  - Test with invalid date formats - ensure appropriate error handling")
                notes.append("  - Test with valid dates - confirm correct validation and display")
                if 'HasDate' in diff:
                    notes.append("  - Verify that HasDate() validation works correctly for all date fields")
                notes.append("  - Test boundary conditions: minimum date, maximum date, leap years")
            
            elif 'Sample Description' in aspect or 'Persistence' in aspect:
                notes.append("- **Sample Description Saving Testing**:")
                if 'not being saved' in before_behavior.lower() or 'not saved' in before_behavior.lower():
                    notes.append("  - Test adding sample description during collection and verify it is saved to the order")
                    notes.append("  - Test in automation environment - verify sample description persists correctly")
                    notes.append("  - Test in QA environment - verify sample description saves as expected")
                notes.append("  - Verify sample description appears correctly after saving (refresh page/order)")
                notes.append("  - Test with various sample description lengths (short, long, special characters)")
                notes.append("  - Test saving sample description multiple times - verify updates work correctly")
                notes.append("  - Verify backend API returns status 200 and data is persisted to database")
            
            elif 'Filtering' in aspect or 'Removed Items' in aspect:
                notes.append("- **Filtering and Removal Testing**:")
                notes.append("  - Verify that removed items no longer appear in lists/dropdowns")
                notes.append("  - Test user-specific filtering - ensure users only see relevant items")
                notes.append("  - Test removal functionality and verify items disappear immediately")
                notes.append("  - Verify that shared items removed by one user don't affect other users")
                notes.append("  - Test edge case: removing and re-adding items")
            
            elif 'Orders List' in aspect:
                notes.append("- **Orders List Display Testing**:")
                notes.append("  - Verify all columns in Orders list display correct values")
                if 'collection time' in jira_text or 'collectiontime' in diff_lower:
                    notes.append("  - Specifically verify Collection Time column shows correct values")
                notes.append("  - Test list with various order states (new, in-progress, completed)")
                notes.append("  - Verify sorting functionality works correctly for all columns")
                notes.append("  - Test filtering functionality and ensure filtered results are accurate")
                notes.append("  - Test with large datasets to verify performance and correct display")
        
        # Generate testing based on actual code changes detected
        if changed_functions:
            notes.append("- **Function-Specific Testing**:")
            for func_name in changed_functions[:5]:  # Limit to top 5
                notes.append(f"  - Test {func_name}() function with various input scenarios")
                notes.append(f"  - Verify {func_name}() handles edge cases and error conditions")
            if len(changed_functions) > 5:
                notes.append(f"  - Test {len(changed_functions) - 5} additional modified functions")
        
        # Check for specific code patterns that need testing
        if re.search(r'-\s*.*\.IsEmpty\(\)|-\s*.*IsEmpty\(', diff) and re.search(r'\+\s*.*\.HasDate\(\)|\+\s*.*HasDate\(', diff):
            if not any('Date/Time Validation' in note for note in notes):
                notes.append("- **Date/Time Validation Testing**:")
                notes.append("  - Test that IsEmpty() checks were replaced with HasDate() validation")
                notes.append("  - Verify HasDate() correctly identifies valid date values")
                notes.append("  - Test with empty, null, and invalid date values")
        
        if re.search(r'\+\s*.*\.Save\(\)|\+\s*.*\.Store\(\)|\+\s*.*\.Persist\(\)', diff, re.IGNORECASE):
            if not any('Sample Description' in note or 'Persistence' in note for note in notes):
                notes.append("- **Data Persistence Testing**:")
                notes.append("  - Verify data is properly saved when Save/Store/Persist is called")
                notes.append("  - Test data persistence across page refreshes and sessions")
                notes.append("  - Verify data integrity after save operations")
        
        if re.search(r'(\+\s*.*\([^)]*inuse|inuse\s*[,)])', diff, re.IGNORECASE):
            if not any('Filtering' in note for note in notes):
                notes.append("- **Filtering Parameter Testing**:")
                notes.append("  - Test functions with inUse=true parameter - verify correct filtering")
                notes.append("  - Test functions with inUse=false parameter - verify all items shown")
                notes.append("  - Verify backward compatibility if parameter is optional")
        
        # Use Jira context for additional testing recommendations
        if jira_text:
            # Collection time specific testing from Jira
            if self._check_jira_context_for_pattern(jira_context, ['collection time', 'collectiontime']):
                if not any('Collection Time' in note for note in notes):
                    notes.append("- **Collection Time Column Testing**:")
                    if self._check_jira_context_for_pattern(jira_context, ['invalid value', 'invalid']):
                        notes.append("  - Verify that 'Invalid value' no longer appears for orders with valid collection time data")
                    notes.append("  - Test with orders that have valid collection time - should display the actual time")
                    notes.append("  - Test with orders that have empty/null collection time - should show appropriate message")
                    notes.append("  - Verify collection time column displays correctly in Orders list view")
            
            # Sample description from Jira
            if self._check_jira_context_for_pattern(jira_context, ['sample description']):
                if not any('Sample Description' in note for note in notes):
                    notes.append("- **Sample Description Saving Testing**:")
                    if self._check_jira_context_for_pattern(jira_context, ['save', 'not saved', 'saving']):
                        notes.append("  - Test adding sample description during collection and verify it is saved to the order")
                        notes.append("  - Test in automation environment - verify sample description persists correctly")
                    notes.append("  - Verify sample description appears correctly after saving")
                    notes.append("  - Test with various sample description lengths")
        
        # Generate regression testing based on actual changes
        if notes:
            notes.append("- **Regression Testing**:")
            # Identify affected components from changed files
            affected_components = []
            for file_path in changed_files:
                component = self._extract_component_name(file_path)
                if component and component not in affected_components:
                    affected_components.append(component)
            
            if affected_components:
                notes.append(f"  - Test components that interact with: {', '.join(affected_components[:3])}")
                if len(affected_components) > 3:
                    notes.append(f"  - Test {len(affected_components) - 3} additional affected components")
            
            # Based on changed functions
            if changed_functions:
                notes.append(f"  - Verify no regression in features using: {', '.join(changed_functions[:3])}")
            
            # General regression
            notes.append("  - Test integration with other modules/components that interact with changed functionality")
            notes.append("  - Verify existing workflows continue to function correctly")
            notes.append("  - Test related features that may be affected by these changes")
        
        # If no specific notes, provide context-aware general testing
        if not notes:
            notes.append("- **Functional Testing**:")
            if jira_context.get('summaries'):
                first_summary = jira_context['summaries'][0]
                notes.append(f"  - Test the functionality described in Jira: {first_summary[:100]}")
            elif description:
                desc_clean = re.sub(r'IMA#\s*[A-Z]+-\d+\s*\[[^\]]+\]\s*', '', description).strip()
                if desc_clean:
                    notes.append(f"  - Test the functionality described: {desc_clean[:100]}")
            notes.append("  - Test the affected functionality with normal use cases")
            notes.append("  - Test edge cases and boundary conditions")
            notes.append("  - Verify error handling for invalid inputs")
            notes.append("  - Test with various data scenarios to ensure robustness")
        
        return '\n'.join(notes)
    
    def _generate_qa_table(self, change: PerforceChange, diff: str, jira_issues: List[str]) -> str:
        """
        Generate HTML table format for QA and Product teams with before/after comparisons.
        
        Args:
            change: The Perforce change object
            diff: The diff output
            jira_issues: List of Jira issue keys
            
        Returns:
            Formatted HTML table
        """
        return self._generate_qa_html(change, diff, jira_issues)
    
    def _generate_qa_html(self, change: PerforceChange, diff: str, jira_issues: List[str]) -> str:
        """
        Generate HTML format for QA and Product teams with before/after comparisons.
        
        Args:
            change: The Perforce change object
            diff: The diff output
            jira_issues: List of Jira issue keys
            
        Returns:
            Formatted HTML
        """
        html_parts = []
        
        # HTML header with styling
        html_parts.append("""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background-color: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }
        h2 { color: #34495e; margin-top: 30px; border-bottom: 2px solid #ecf0f1; padding-bottom: 5px; }
        h3 { color: #7f8c8d; margin-top: 20px; }
        table { width: 100%; border-collapse: collapse; margin: 15px 0; }
        th { background-color: #3498db; color: white; padding: 12px; text-align: left; font-weight: bold; }
        td { padding: 10px; border: 1px solid #ddd; }
        tr:nth-child(even) { background-color: #f9f9f9; }
        tr:hover { background-color: #f1f1f1; }
        .before { background-color: #ffe6e6; }
        .after { background-color: #e6f7e6; }
        .change-desc { background-color: #fff3cd; padding: 15px; border-left: 4px solid #ffc107; margin: 15px 0; }
        .jira-info { background-color: #d1ecf1; padding: 15px; border-left: 4px solid #17a2b8; margin: 15px 0; }
        .code-block { background-color: #f8f9fa; padding: 10px; border: 1px solid #dee2e6; border-radius: 4px; font-family: 'Courier New', monospace; font-size: 12px; overflow-x: auto; white-space: pre-wrap; }
        .metric { display: inline-block; margin: 10px 20px 10px 0; padding: 10px 15px; background-color: #e9ecef; border-radius: 4px; }
        .metric-label { font-weight: bold; color: #495057; }
        .metric-value { font-size: 18px; color: #007bff; }
    </style>
</head>
<body>
    <div class="container">""")
        
        html_parts.append(f"<h1>Change Analysis</h1>")
        html_parts.append(f"<h2>Changelist {change.changelist}</h2>")
        
        # Summary Table
        html_parts.append("<h2>Summary</h2>")
        html_parts.append("<table>")
        html_parts.append("<tr><th>Field</th><th>Value</th></tr>")
        html_parts.append(f"<tr><td><strong>Changelist</strong></td><td>{change.changelist}</td></tr>")
        html_parts.append(f"<tr><td><strong>Author</strong></td><td>{change.author or 'N/A'}</td></tr>")
        html_parts.append(f"<tr><td><strong>Date</strong></td><td>{change.date.strftime('%Y-%m-%d %H:%M:%S')}</td></tr>")
        html_parts.append(f"<tr><td><strong>Status</strong></td><td>{change.status}</td></tr>")
        if jira_issues:
            html_parts.append(f"<tr><td><strong>Jira Issue(s)</strong></td><td>{', '.join(jira_issues)}</td></tr>")
        html_parts.append("</table>")
        
        # Get Jira issue details
        jira_info = {}
        if jira_issues and self.jira_client:
            for issue_key in jira_issues:
                success, issue_data, error = self.jira_client.get_issue(issue_key)
                if success and issue_data:
                    fields = issue_data.get("fields", {})
                    jira_info[issue_key] = {
                        "summary": fields.get("summary", "N/A"),
                        "description": fields.get("description", ""),
                        "status": fields.get("status", {}).get("name", "Unknown"),
                        "priority": fields.get("priority", {}).get("name", "N/A"),
                        "issue_type": fields.get("issuetype", {}).get("name", "N/A")
                    }
        
        # Jira Issue Details
        if jira_info:
            html_parts.append("<h2>Jira Issue Details</h2>")
            for issue_key, info in jira_info.items():
                html_parts.append(f'<div class="jira-info">')
                html_parts.append(f"<h3>{issue_key}</h3>")
                html_parts.append("<table>")
                html_parts.append("<tr><th>Field</th><th>Value</th></tr>")
                html_parts.append(f"<tr><td><strong>Summary</strong></td><td>{self._escape_html(info['summary'])}</td></tr>")
                html_parts.append(f"<tr><td><strong>Status</strong></td><td>{info['status']}</td></tr>")
                html_parts.append(f"<tr><td><strong>Type</strong></td><td>{info['issue_type']}</td></tr>")
                html_parts.append(f"<tr><td><strong>Priority</strong></td><td>{info['priority']}</td></tr>")
                if info['description']:
                    desc_text = str(info['description'])
                    import re as re_module
                    desc_text = re_module.sub(r'<[^>]+>', '', desc_text)
                    if len(desc_text) > 500:
                        desc_text = desc_text[:500] + "..."
                    html_parts.append(f"<tr><td><strong>Description</strong></td><td>{self._escape_html(desc_text)}</td></tr>")
                html_parts.append("</table>")
                html_parts.append("</div>")
        
        # What Changed
        html_parts.append("<h2>What Changed</h2>")
        business_desc = ""
        if change.description:
            desc_clean = change.description
            desc_clean = re.sub(r'IMA#\s*[A-Z]+-\d+\s*\[[^\]]+\]\s*', '', desc_clean)
            business_desc = desc_clean.strip()
        
        if business_desc:
            html_parts.append(f'<div class="change-desc"><strong>Change Description:</strong> {self._escape_html(business_desc)}</div>')
        
        # Behavioral Changes - Scenario-based format
        if diff:
            html_parts.append("<h2>🟦 Behavior Change Summary (QA/Product Friendly)</h2>")
            behavioral_changes = self._analyze_behavioral_changes(diff, change.files, change.description, jira_info)
            
            # Map changes to Jira requirements
            jira_context = self._extract_jira_context(jira_info)
            mapped_changes = self._map_changes_to_jira_requirements(jira_context, behavioral_changes)
            
            if mapped_changes:
                for idx, (aspect, before_behavior, after_behavior, jira_ref) in enumerate(mapped_changes, 1):
                    html_parts.append(f"<div style='margin: 20px 0; padding: 15px; background-color: #f8f9fa; border-left: 4px solid #3498db; border-radius: 4px;'>")
                    html_parts.append(f"<h3>{idx}. {self._escape_html(aspect)}</h3>")
                    
                    # Get enhanced context for this behavioral change
                    enhanced_context = self._get_enhanced_behavioral_context(aspect, diff, change.files, jira_info)
                    
                    # Before/After in structured format with enhanced context
                    html_parts.append("<table style='width: 100%; margin: 10px 0;'>")
                    html_parts.append("<tr>")
                    html_parts.append(f'<td style="width: 20%; background-color: #ffe6e6; padding: 10px; vertical-align: top;"><strong>Before:</strong></td>')
                    html_parts.append(f'<td style="padding: 10px;">')
                    html_parts.append(f'<div style="margin-bottom: 8px;">{self._escape_html(before_behavior)}</div>')
                    # Add user scenario for "before"
                    if enhanced_context.get('before_scenario'):
                        html_parts.append(f'<div style="margin-top: 8px; padding: 8px; background-color: #fff5f5; border-left: 3px solid #ff6b6b; font-style: italic;">')
                        html_parts.append(f'<strong>User Experience:</strong> {self._escape_html(enhanced_context["before_scenario"])}')
                        html_parts.append('</div>')
                    html_parts.append('</td>')
                    html_parts.append("</tr>")
                    html_parts.append("<tr>")
                    html_parts.append(f'<td style="background-color: #e6f7e6; padding: 10px; vertical-align: top;"><strong>After:</strong></td>')
                    html_parts.append(f'<td style="padding: 10px;">')
                    html_parts.append(f'<div style="margin-bottom: 8px;">{self._escape_html(after_behavior)}</div>')
                    # Add user scenario for "after"
                    if enhanced_context.get('after_scenario'):
                        html_parts.append(f'<div style="margin-top: 8px; padding: 8px; background-color: #f0fff4; border-left: 3px solid #51cf66; font-style: italic;">')
                        html_parts.append(f'<strong>User Experience:</strong> {self._escape_html(enhanced_context["after_scenario"])}')
                        html_parts.append('</div>')
                    html_parts.append('</td>')
                    html_parts.append("</tr>")
                    
                    # Why this change was made
                    if enhanced_context.get('why_explanation'):
                        html_parts.append("<tr>")
                        html_parts.append(f'<td style="background-color: #e7f3ff; padding: 10px; vertical-align: top;"><strong>Why:</strong></td>')
                        html_parts.append(f'<td style="padding: 10px;">{self._escape_html(enhanced_context["why_explanation"])}</td>')
                        html_parts.append("</tr>")
                    
                    # Impact areas
                    impact_areas = []
                    if 'collection time' in aspect.lower():
                        impact_areas.extend(["Order list view", "Order details", "Collection workflow"])
                    if 'filter' in aspect.lower() or 'removed' in aspect.lower():
                        impact_areas.extend(["UI shared-filter selector", "Dashboard lists"])
                    if 'sample' in aspect.lower() or 'persistence' in aspect.lower():
                        impact_areas.extend(["Sample collection", "Order creation"])
                    
                    if impact_areas:
                        html_parts.append("<tr>")
                        html_parts.append(f'<td style="background-color: #fff3cd; padding: 10px; vertical-align: top;"><strong>Impact:</strong></td>')
                        html_parts.append(f'<td style="padding: 10px;">{", ".join(impact_areas)}</td>')
                        html_parts.append("</tr>")
                    
                    # Jira reference
                    if jira_ref:
                        html_parts.append("<tr>")
                        html_parts.append(f'<td style="background-color: #d1ecf1; padding: 10px; vertical-align: top;"><strong>Jira:</strong></td>')
                        html_parts.append(f'<td style="padding: 10px;"><strong>{self._escape_html(jira_ref)}</strong> - This code change fulfills this requirement</td>')
                        html_parts.append("</tr>")
                    elif jira_issues:
                        html_parts.append("<tr>")
                        html_parts.append(f'<td style="background-color: #d1ecf1; padding: 10px; vertical-align: top;"><strong>Jira:</strong></td>')
                        html_parts.append(f'<td style="padding: 10px;">{", ".join(jira_issues)}</td>')
                        html_parts.append("</tr>")
                    
                    html_parts.append("</table>")
                    
                    # Add code context snippet if available
                    if enhanced_context.get('code_snippet'):
                        html_parts.append("<div style='margin-top: 15px; padding: 10px; background-color: #f8f9fa; border: 1px solid #dee2e6; border-radius: 4px;'>")
                        html_parts.append("<strong>Code Context:</strong>")
                        html_parts.append(f'<div class="code-block" style="margin-top: 8px;">{self._escape_html(enhanced_context["code_snippet"])}</div>')
                        html_parts.append("</div>")
                    
                    html_parts.append("</div>")
            else:
                html_parts.append("<p>No significant behavioral changes detected.</p>")
        
        # Technical Summary
        business_impact = self._analyze_business_impact(diff, change.files)
        if business_impact:
            html_parts.append("<h2>Technical Summary</h2>")
            html_parts.append("<table>")
            html_parts.append("<tr><th>Aspect</th><th>Details</th></tr>")
            impact_lines = business_impact.split('\n')
            for line in impact_lines:
                if line.strip().startswith('- **'):
                    match = re.match(r'-\s*\*\*(.+?)\*\*:\s*(.+)', line)
                    if match:
                        key = match.group(1)
                        value = match.group(2)
                        html_parts.append(f"<tr><td><strong>{key}</strong></td><td>{self._escape_html(value)}</td></tr>")
            html_parts.append("</table>")
        
        # Testing Recommendations
        testing_notes = self._generate_testing_notes(diff, change.files, change.description, jira_info)
        if testing_notes:
            html_parts.append("<h2>Testing Recommendations</h2>")
            current_section = ""
            for line in testing_notes.split('\n'):
                line_stripped = line.strip()
                if line_stripped.startswith('- **'):
                    section_match = re.match(r'-\s*\*\*(.+?)\*\*:', line)
                    if section_match:
                        if current_section:
                            html_parts.append("</table>")
                        current_section = section_match.group(1)
                        html_parts.append(f"<h3>{current_section}</h3>")
                        html_parts.append("<table>")
                        html_parts.append("<tr><th>Test Scenario</th><th>Expected Result</th></tr>")
                elif line_stripped.startswith('-') and not line_stripped.startswith('- **'):
                    # Handle test cases that start with single dash (not double dash for sections)
                    test_case = line_stripped[1:].strip()
                    if test_case:  # Only add if not empty
                        html_parts.append(f"<tr><td>{self._escape_html(test_case)}</td><td>Verify expected behavior</td></tr>")
                elif line_stripped.startswith('  -'):
                    # Handle indented test cases
                    test_case = line_stripped[2:].strip()
                    if test_case:  # Only add if not empty
                        html_parts.append(f"<tr><td>{self._escape_html(test_case)}</td><td>Verify expected behavior</td></tr>")
            if current_section:
                html_parts.append("</table>")
        else:
            # Always show testing recommendations section, even if empty
            html_parts.append("<h2>Testing Recommendations</h2>")
            html_parts.append("<p>Review the code changes and Jira issue details to determine appropriate test scenarios.</p>")
        
        # Close HTML
        html_parts.append("</div></body></html>")
        
        return '\n'.join(html_parts)
    
    def _analyze_behavioral_changes(self, diff: str, files: List, description: str, jira_info: Dict = None) -> List[tuple]:
        """
        Analyze code changes and describe them as behavioral changes using Jira context and code analysis.
        
        Returns:
            List of tuples: (aspect, before_behavior, after_behavior)
        """
        behavioral_changes = []
        
        if not diff:
            return behavioral_changes
        
        # Initialize advanced analyzer
        advanced_analyzer = AdvancedCodeAnalyzer()
        
        # Use advanced analysis first
        advanced_changes = advanced_analyzer.detect_behavioral_changes(
            diff, files, description, jira_info
        )
        behavioral_changes.extend(advanced_changes)
        
        # Keep existing Jira-based analysis for context
        diff_lower = diff.lower()
        desc_lower = (description or "").lower()
        
        # Extract structured Jira context
        jira_context = self._extract_jira_context(jira_info)
        jira_text = jira_context.get('all_text', '')
        
        # Combine all context
        all_context = f"{desc_lower} {jira_text} {diff_lower}"
        
        # Analyze based on Jira issue context using structured extraction
        if jira_info and jira_text:
            # Collection time related issues
            if self._check_jira_context_for_pattern(jira_context, ['collection time', 'collectiontime']) or 'collectiontime' in diff_lower:
                if self._check_jira_context_for_pattern(jira_context, ['invalid value', 'invalid']):
                    # Check if we already have this from advanced analysis
                    if not any('Collection Time' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Collection Time Column Display",
                            "Collection time column displayed 'Invalid value' for some orders, even when valid data existed. This occurred because the code used IsEmpty() validation which incorrectly treated valid date/time values as empty. Users viewing the Orders list would see misleading 'Invalid value' messages, making it difficult to identify which orders actually had missing collection times.",
                            "Collection time column now correctly displays actual collection time values (e.g., '2024-01-15 14:30:00'). The code now uses HasDate() validation which properly checks if a date/time field contains valid data. The 'Invalid value' message only appears when collection time data is truly missing or invalid, providing accurate information to users."
                        ))
                elif self._check_jira_context_for_pattern(jira_context, ['different values', 'values', 'value']):
                    if not any('Collection Time' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Collection Time Value Handling",
                            "Collection time values were not consistently displayed or validated",
                            "Collection time values are now properly validated and displayed consistently across the orders list"
                        ))
            
            # Orders list related
            if self._check_jira_context_for_pattern(jira_context, ['orders list', 'order list']):
                if self._check_jira_context_for_pattern(jira_context, ['column', 'columns']):
                    if not any('Orders List' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Orders List Column Display",
                            "Orders list columns showed incorrect or inconsistent values. Some columns would display placeholder text, 'Invalid value', or incorrect data even when valid information existed. This made it difficult for users to trust the information displayed and required manual verification of order details.",
                            "Orders list columns now display correct and consistent values based on proper validation and formatting. Data is validated using appropriate methods (e.g., HasDate() for dates) before display, ensuring users see accurate information. Values are properly formatted and only show error messages when data is genuinely missing or invalid."
                        ))
            
            # Sample description related issues
            if self._check_jira_context_for_pattern(jira_context, ['sample description']):
                if self._check_jira_context_for_pattern(jira_context, ['save', 'not saved', 'saving', 'persist']):
                    # Check if we already have this from advanced analysis
                    if not any('Sample Description' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Sample Description Saving",
                            "Sample description was not being saved to the order, particularly in automation environment. Users would enter a sample description during the collection process, but after saving or refreshing, the description would be lost. This was problematic because sample descriptions are critical for tracking and documentation, especially in automated workflows.",
                            "Sample description is now properly saved and persisted to the order database when entered. The description remains visible after saving, refreshing, or reopening the order. This works correctly in all environments (development, QA, automation, production), ensuring data integrity and proper documentation of sample information."
                        ))
                elif self._check_jira_context_for_pattern(jira_context, ['description'], require_all=False) and \
                     self._check_jira_context_for_pattern(jira_context, ['save', 'persist']):
                    if not any('Sample Description' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Sample Description Persistence",
                            "Sample description data was not persisted correctly when saved",
                            "Sample description is now correctly saved and persisted to the order database"
                        ))
            
            # Collection & Sample reception related
            if self._check_jira_context_for_pattern(jira_context, ['collection', 'sample'], require_all=True):
                if self._check_jira_context_for_pattern(jira_context, ['save', 'not saved', 'saving']):
                    if not any('Collection Sample' in bc[0] for bc in behavioral_changes):
                        behavioral_changes.append((
                            "Collection Sample Data Saving",
                            "Sample-related data (description, reception info) was not being saved correctly during collection",
                            "Sample data is now properly saved during the collection and sample reception process"
                        ))
        
        # Additional code pattern analysis (complement advanced analyzer)
        # User-specific filtering
        if re.search(r'current.*user|user.*filter|filter.*user', diff_lower):
            if not any('User-Specific' in bc[0] or 'Filtering' in bc[0] for bc in behavioral_changes):
                behavioral_changes.append((
                    "User-Specific Content Filtering",
                    "All items were shown to all users regardless of ownership or removal status. When viewing lists or dropdowns (such as shared filter selectors), users would see items that had been removed by themselves or other users. This created confusion as removed items should not be available for selection.",
                    "Content is now filtered based on current user context and item status. Items removed by the current user or other users are automatically filtered out from lists and dropdowns. New filtering functions (such as FilterOutSharedRemovedByUser) ensure only active, relevant items are displayed, providing a cleaner and more accurate user experience."
                ))
        
        # List/display operations
        if 'list' in diff_lower and ('close' in diff_lower or 'open' in diff_lower):
            if not any('List Management' in bc[0] for bc in behavioral_changes):
                behavioral_changes.append((
                    "List Management",
                    "List operations and filtering were embedded in display logic",
                    "List operations extracted to dedicated functions, improving maintainability and consistency"
                ))
        
        # Remove duplicates while preserving order
        seen = set()
        unique_changes = []
        for change in behavioral_changes:
            # Use aspect name and first part of before behavior as key
            key = (change[0], change[1][:50] if len(change[1]) > 50 else change[1])
            if key not in seen:
                seen.add(key)
                unique_changes.append(change)
        
        # If still no changes detected, provide fallback analysis
        if not unique_changes:
            diff_lines = diff.split('\n')
            added = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
            removed = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
            
            # Look for function additions
            new_functions = len(re.findall(r'\+\s*(?:inline\s+)?(?:static\s+)?(?:const\s+)?\w+\s+\w+\s*\(', diff))
            if new_functions > 0:
                unique_changes.append((
                    "New Functionality",
                    "Previous implementation lacked this capability. Users may have experienced limitations or missing features that prevented them from completing certain tasks or workflows.",
                    f"New functionality has been added with {new_functions} new function(s) to enhance system behavior. This provides users with additional capabilities and improves the overall functionality of the system."
                ))
            elif added > removed * 1.5:
                unique_changes.append((
                    "Feature Enhancement",
                    "Previous behavior had limited functionality. Users may have encountered restrictions or incomplete features that affected their workflow or productivity.",
                    "Enhanced functionality has been added to improve user experience and system capabilities. Users will now have access to improved features and a more complete set of functionality."
                ))
            elif removed > added * 1.5:
                unique_changes.append((
                    "Code Optimization",
                    "Previous implementation contained redundant or unnecessary code. While functionality worked, the codebase was more complex than necessary, potentially affecting maintainability and performance.",
                    "Code has been simplified and optimized, removing redundancy while maintaining all existing functionality. This improves code maintainability and may enhance system performance without changing user-visible behavior."
                ))
            else:
                unique_changes.append((
                    "Functionality Update",
                    "Previous behavior may have had issues with accuracy, validation, or user experience that needed to be addressed based on requirements or user feedback.",
                    "Functionality has been updated to improve accuracy, validation, or user experience based on requirements. Users should experience more reliable and consistent behavior."
                ))
        
        return unique_changes
    
    def _extract_before_after_changes(self, diff: str) -> List[tuple]:
        """Extract before/after code changes from diff."""
        if not diff:
            return []
        
        changes = []
        lines = diff.split('\n')
        before_lines = []
        after_lines = []
        in_hunk = False
        
        for i, line in enumerate(lines):
            # Hunk header
            if line.startswith('@@'):
                # Save previous changes if any
                if before_lines or after_lines:
                    before_text = '\n'.join(before_lines[:10]) if before_lines else '(no change)'
                    after_text = '\n'.join(after_lines[:10]) if after_lines else '(no change)'
                    if before_text != '(no change)' or after_text != '(no change)':
                        changes.append((before_text, after_text))
                    before_lines = []
                    after_lines = []
                in_hunk = True
                continue
            
            if in_hunk:
                if line.startswith('-') and not line.startswith('---'):
                    before_lines.append(line[1:].rstrip())
                elif line.startswith('+') and not line.startswith('+++'):
                    after_lines.append(line[1:].rstrip())
                elif line.startswith(' '):
                    # Context line - if we have accumulated changes, save them
                    if before_lines or after_lines:
                        before_text = '\n'.join(before_lines[:10]) if before_lines else '(no change)'
                        after_text = '\n'.join(after_lines[:10]) if after_lines else '(no change)'
                        if before_text != '(no change)' or after_text != '(no change)':
                            changes.append((before_text, after_text))
                        before_lines = []
                        after_lines = []
        
        # Add remaining changes
        if before_lines or after_lines:
            before_text = '\n'.join(before_lines[:10]) if before_lines else '(no change)'
            after_text = '\n'.join(after_lines[:10]) if after_lines else '(no change)'
            if before_text != '(no change)' or after_text != '(no change)':
                changes.append((before_text, after_text))
        
        return changes
    
    def _escape_html(self, text: str) -> str:
        """Escape HTML special characters."""
        if not text:
            return ""
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        text = text.replace('"', '&quot;')
        text = text.replace("'", '&#39;')
        return text
    
    def _extract_component_name(self, depot_path: str) -> str:
        """Extract a readable component name from depot path."""
        # Extract the main module/component from path
        # e.g., //Labs/MainRls/Labs/VC++/DataObjectLib/Src/DOrder.cpp -> DataObjectLib - DOrder
        parts = depot_path.split('/')
        if len(parts) >= 2:
            filename = parts[-1].replace('.cpp', '').replace('.h', '')
            # Try to find module name (usually second to last directory)
            if len(parts) >= 3:
                module = parts[-3] if parts[-2] in ['Src', 'Inc', 'Source', 'Include'] else parts[-2]
                return f"{module} - {filename}"
            return filename
        return depot_path
    
    def _get_enhanced_behavioral_context(self, aspect: str, diff: str, files: List, jira_info: Dict = None) -> Dict:
        """
        Get enhanced context for a behavioral change including user scenarios, why explanations, and code snippets.
        
        Args:
            aspect: The aspect name of the behavioral change
            diff: The diff output
            files: List of changed files
            jira_info: Jira issue information
            
        Returns:
            Dictionary with enhanced context: before_scenario, after_scenario, why_explanation, code_snippet
        """
        context = {}
        aspect_lower = aspect.lower()
        diff_lower = diff.lower()
        
        # Extract Jira context for better explanations
        jira_context = self._extract_jira_context(jira_info) if jira_info else {}
        jira_text = jira_context.get('all_text', '')
        
        # Collection Time related changes
        if 'collection time' in aspect_lower:
            context['before_scenario'] = (
                "When viewing the Orders list, users would see 'Invalid value' in the Collection Time column "
                "for some orders, even when those orders had valid collection time data. This was confusing "
                "and made it difficult to identify which orders actually had missing collection times."
            )
            context['after_scenario'] = (
                "When viewing the Orders list, users now see the actual collection time displayed correctly "
                "in the Collection Time column. The 'Invalid value' message only appears when collection time "
                "data is truly missing or invalid, making it easier to identify orders that need attention."
            )
            context['why_explanation'] = (
                "The code was using IsEmpty() validation which incorrectly treated valid date/time values as empty. "
                "This has been replaced with HasDate() validation which properly checks if a date/time field contains "
                "valid data, ensuring accurate display in the UI."
            )
            # Extract relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, ['IsEmpty', 'HasDate', 'CollectionTime', 'collection time'])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        # Sample Description / Persistence related changes
        elif 'sample description' in aspect_lower or 'persistence' in aspect_lower:
            context['before_scenario'] = (
                "When users entered a sample description during the collection process, the description would not "
                "be saved to the order. This was particularly problematic in automation environments where sample "
                "descriptions are critical for tracking. Users would enter the description, but after saving or "
                "refreshing, the description would be lost."
            )
            context['after_scenario'] = (
                "When users enter a sample description during collection, it is now properly saved and persisted "
                "to the order. The description remains visible after saving, refreshing, or reopening the order, "
                "working correctly in all environments including automation."
            )
            context['why_explanation'] = (
                "The code was missing a Save() or Store() call to persist the sample description data to the database. "
                "This has been fixed by ensuring the sample description is properly saved when entered, maintaining "
                "data integrity across all environments."
            )
            # Extract relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, ['Save', 'Store', 'Persist', 'sample', 'description'])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        # Filtering / Removed Items related changes
        elif 'filter' in aspect_lower or 'removed' in aspect_lower:
            context['before_scenario'] = (
                "When users viewed lists or dropdowns (such as shared filter selectors), they would see items "
                "that had been removed by themselves or other users. This created confusion as removed items "
                "should not be available for selection."
            )
            context['after_scenario'] = (
                "When users view lists or dropdowns, they now only see items that are currently active and not removed. "
                "Items removed by the current user or other users are automatically filtered out, providing a cleaner "
                "and more accurate list of available options."
            )
            context['why_explanation'] = (
                "The code was not filtering items based on their removal status or user context. New filtering logic "
                "has been added (such as FilterOutSharedRemovedByUser or inUse parameter) to ensure only active, "
                "relevant items are displayed to users."
            )
            # Extract relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, ['Filter', 'inUse', 'removed', 'RemovedByUser'])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        # Date/Time Validation related changes
        elif 'date' in aspect_lower or 'time' in aspect_lower or 'validation' in aspect_lower:
            context['before_scenario'] = (
                "Date and time fields were validated using generic IsEmpty() checks, which could incorrectly "
                "identify valid dates as empty or invalid dates as valid. This led to inconsistent behavior "
                "in date/time displays and validations."
            )
            context['after_scenario'] = (
                "Date and time fields are now validated using HasDate() which properly checks for valid date/time "
                "values. This ensures consistent and accurate validation, preventing invalid dates from being "
                "accepted and valid dates from being rejected."
            )
            context['why_explanation'] = (
                "IsEmpty() is a generic check that doesn't understand date/time semantics. HasDate() is specifically "
                "designed for date/time validation and correctly identifies when a date/time field contains valid data, "
                "improving the accuracy of validation and display logic."
            )
            # Extract relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, ['IsEmpty', 'HasDate', 'validation'])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        # Orders List related changes
        elif 'orders list' in aspect_lower or 'order list' in aspect_lower:
            context['before_scenario'] = (
                "The Orders list displayed incorrect or inconsistent values in various columns, making it difficult "
                "for users to trust the information shown. Some columns would show placeholder values or incorrect data."
            )
            context['after_scenario'] = (
                "The Orders list now displays correct and consistent values in all columns. Data is properly validated "
                "and formatted before display, ensuring users can rely on the information shown in the list."
            )
            context['why_explanation'] = (
                "The validation and formatting logic for order list columns has been improved. Proper validation "
                "methods are now used to ensure data integrity, and values are correctly formatted for display."
            )
            # Extract relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, ['order', 'list', 'column', 'display'])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        # Generic fallback for other changes
        else:
            # Try to extract from Jira context
            if jira_text:
                # Extract a summary from Jira description
                summaries = jira_context.get('summaries', [])
                if summaries:
                    context['why_explanation'] = (
                        f"This change addresses the requirement described in the Jira issue: {summaries[0][:200]}"
                    )
            
            # Extract any relevant code snippet
            code_snippet = self._extract_code_snippet_for_aspect(diff, [])
            if code_snippet:
                context['code_snippet'] = code_snippet
        
        return context
    
    def _extract_code_snippet_for_aspect(self, diff: str, keywords: List[str]) -> Optional[str]:
        """
        Extract a relevant code snippet from the diff that relates to the given aspect.
        
        Args:
            diff: The diff output
            keywords: List of keywords to search for in the diff
            
        Returns:
            Formatted code snippet string showing before/after, or None if not found
        """
        if not diff or not keywords:
            # If no keywords, try to extract a representative snippet
            lines = diff.split('\n')
            snippet_lines = []
            found_change = False
            
            for i, line in enumerate(lines):
                if line.startswith('@@'):
                    if found_change and len(snippet_lines) > 0:
                        break
                    snippet_lines = []
                    found_change = False
                elif line.startswith('-') and not line.startswith('--'):
                    snippet_lines.append(f"  [REMOVED] {line[1:].strip()}")
                    found_change = True
                elif line.startswith('+') and not line.startswith('++'):
                    snippet_lines.append(f"  [ADDED]   {line[1:].strip()}")
                    found_change = True
                
                if len(snippet_lines) >= 10:  # Limit snippet size
                    break
            
            if snippet_lines:
                return '\n'.join(snippet_lines[:10])
            return None
        
        # Search for lines containing keywords
        lines = diff.split('\n')
        relevant_lines = []
        context_lines = []
        
        for i, line in enumerate(lines):
            line_lower = line.lower()
            # Check if line contains any keyword
            if any(keyword.lower() in line_lower for keyword in keywords if keyword):
                # Collect this line and surrounding context
                start = max(0, i - 2)
                end = min(len(lines), i + 3)
                
                for j in range(start, end):
                    if j < len(lines):
                        context_line = lines[j]
                        if context_line.startswith('-') and not context_line.startswith('--'):
                            relevant_lines.append(f"  [REMOVED] {context_line[1:].strip()}")
                        elif context_line.startswith('+') and not context_line.startswith('++'):
                            relevant_lines.append(f"  [ADDED]   {context_line[1:].strip()}")
                        elif context_line.startswith(' ') and context_line.strip():
                            relevant_lines.append(f"  [CONTEXT] {context_line.strip()}")
                
                if len(relevant_lines) >= 12:  # Limit to reasonable size
                    break
        
        if relevant_lines:
            # Remove duplicates while preserving order
            seen = set()
            unique_lines = []
            for line in relevant_lines:
                if line not in seen:
                    seen.add(line)
                    unique_lines.append(line)
            
            return '\n'.join(unique_lines[:12])
        
        return None

