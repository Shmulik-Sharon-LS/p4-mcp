"""
Change analyzer for generating human-readable descriptions from code diffs.
"""

import re
from typing import List, Dict, Optional
from perforce_client import PerforceChange, PerforceClient
from jira_client import JiraClient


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
        Generate a product and QA-friendly description of the change.
        
        Args:
            change: The Perforce change object
            diff: The diff output
            jira_issues: List of Jira issue keys
            
        Returns:
            QA-friendly description text
        """
        qa_parts = []
        
        # Start with Jira context if available
        if jira_issues:
            qa_parts.append(f"**Related Issue(s):** {', '.join(jira_issues)}")
            qa_parts.append("")
        
        # Extract business context from changelist description
        if change.description:
            # Try to extract the meaningful part (after IMA# issue key)
            desc_clean = change.description
            # Remove IMA# LAB-XXXX pattern and version info
            desc_clean = re.sub(r'IMA#\s*[A-Z]+-\d+\s*\[[^\]]+\]\s*', '', desc_clean)
            desc_clean = desc_clean.strip()
            
            if desc_clean:
                qa_parts.append("### What Changed")
                qa_parts.append(desc_clean)
                qa_parts.append("")
        
        # Analyze what the code change does in business terms
        business_impact = self._analyze_business_impact(diff, change.files)
        if business_impact:
            qa_parts.append("### Technical Summary")
            qa_parts.append(business_impact)
            qa_parts.append("")
        
        # Generate testing recommendations
        testing_notes = self._generate_testing_notes(diff, change.files)
        if testing_notes:
            qa_parts.append("### Testing Recommendations")
            qa_parts.append(testing_notes)
            qa_parts.append("")
        
        # List affected areas
        if change.files:
            qa_parts.append("### Affected Areas")
            cpp_files = [f for f in change.files if f.file_type == "cpp"]
            header_files = [f for f in change.files if f.file_type == "header"]
            
            if cpp_files:
                qa_parts.append("**Modified Components:**")
                for file in cpp_files:
                    # Extract component name from path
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
        
        # Extract Jira context
        jira_summary = ""
        jira_description = ""
        issue_type = ""
        if jira_info:
            for issue_key, info in jira_info.items():
                jira_summary = (info.get('summary', '') or '').lower()
                jira_description = (info.get('description', '') or '').lower()
                issue_type = info.get('issue_type', '').lower()
                break
        
        # Combine context
        all_context = f"{desc_lower} {jira_summary} {jira_description} {diff_lower}"
        
        # Collection time specific testing (based on Jira or code)
        if ('collection time' in jira_summary or 'collection time' in jira_description or 
            'collectiontime' in diff_lower or 'collection time' in desc_lower):
            notes.append("- **Collection Time Column Testing**:")
            
            if 'invalid value' in jira_summary or 'invalid' in jira_description:
                notes.append("  - Verify that 'Invalid value' no longer appears for orders with valid collection time data")
                notes.append("  - Test with orders that have valid collection time - should display the actual time")
                notes.append("  - Test with orders that have empty/null collection time - should show appropriate message")
                notes.append("  - Verify collection time column displays correctly in Orders list view")
                notes.append("  - Test with different date/time formats to ensure proper parsing")
            else:
                notes.append("  - Verify collection time displays correctly in orders list")
                notes.append("  - Test with various collection time values (valid dates, empty, null)")
                notes.append("  - Validate collection time column formatting and sorting")
                notes.append("  - Test edge cases: very old dates, future dates, timezone variations")
        
        # Validation logic testing
        if ('isempty' in diff_lower and 'hasdate' in diff_lower) or 'validation' in all_context:
            notes.append("- **Date/Time Validation Testing**:")
            notes.append("  - Test with empty date/time fields - verify proper handling")
            notes.append("  - Test with invalid date formats - ensure appropriate error handling")
            notes.append("  - Test with valid dates - confirm correct validation and display")
            notes.append("  - Verify that HasDate() validation works correctly for all date fields")
            notes.append("  - Test boundary conditions: minimum date, maximum date, leap years")
        
        # Orders list display testing
        if ('orders list' in jira_summary or 'order list' in jira_description or 
            ('order' in diff_lower and 'list' in diff_lower)):
            notes.append("- **Orders List Display Testing**:")
            notes.append("  - Verify all columns in Orders list display correct values")
            if 'collection time' in all_context:
                notes.append("  - Specifically verify Collection Time column shows correct values")
            notes.append("  - Test list with various order states (new, in-progress, completed)")
            notes.append("  - Verify sorting functionality works correctly for all columns")
            notes.append("  - Test filtering functionality and ensure filtered results are accurate")
            notes.append("  - Test with large datasets to verify performance and correct display")
        
        # Filtering functionality testing
        if ('filter' in diff_lower and ('user' in diff_lower or 'removed' in diff_lower)) or 'removed' in desc_lower:
            notes.append("- **Filtering and Removal Testing**:")
            notes.append("  - Verify that removed items no longer appear in lists/dropdowns")
            notes.append("  - Test user-specific filtering - ensure users only see relevant items")
            notes.append("  - Test removal functionality and verify items disappear immediately")
            notes.append("  - Verify that shared items removed by one user don't affect other users")
            notes.append("  - Test edge case: removing and re-adding items")
        
        # Sample description saving testing
        if ('sample description' in jira_summary or 'sample description' in jira_description or 
            ('sample' in diff_lower and 'description' in diff_lower)):
            notes.append("- **Sample Description Saving Testing**:")
            if 'save' in jira_summary or 'save' in jira_description or 'not saved' in jira_summary:
                notes.append("  - Test adding sample description during collection and verify it is saved to the order")
                notes.append("  - Test in automation environment - verify sample description persists correctly")
                notes.append("  - Test in QA environment - verify sample description saves as expected")
                notes.append("  - Verify sample description appears correctly after saving (refresh page/order)")
                notes.append("  - Test with various sample description lengths (short, long, special characters)")
                notes.append("  - Test saving sample description multiple times - verify updates work correctly")
                notes.append("  - Verify backend API returns status 200 and data is persisted to database")
            else:
                notes.append("  - Test sample description functionality during collection process")
                notes.append("  - Verify sample description is saved and displayed correctly")
                notes.append("  - Test with different environments (automation, QA, production)")
        
        # Collection & Sample reception testing
        if ('collection' in jira_summary and 'sample' in jira_summary) or ('collection' in jira_description and 'sample' in jira_description):
            notes.append("- **Collection & Sample Reception Testing**:")
            notes.append("  - Test the complete flow: login to labos, go to collection, load patient with uncollected orders")
            notes.append("  - Test adding sample description and clicking save (V button)")
            notes.append("  - Verify sample description is saved to the order after clicking save")
            notes.append("  - Test with patient ID 317135680 (or similar) with uncollected orders")
            notes.append("  - Verify the fix works in automation environment where the issue was reported")
            notes.append("  - Test that the issue does not occur in QA environment (should work as expected)")
        
        # Dashboard-related testing (if applicable)
        if 'dashboard' in all_context:
            notes.append("- **Dashboard Management Testing**:")
            if 'inuse' in diff_lower or 'in use' in desc_lower:
                notes.append("  - Test filtering dashboards by 'In Use' status")
                notes.append("  - Verify only active dashboards appear when filtered")
            if 'remove' in desc_lower or 'removed' in diff_lower:
                notes.append("  - Test removing shared dashboards")
                notes.append("  - Verify removed dashboards disappear from dropdown lists")
                notes.append("  - Test that removal is user-specific and doesn't affect other users")
        
        # Function parameter changes testing
        if re.search(r'(\+\s*.*\([^)]*inuse|inuse\s*[,)])', diff, re.IGNORECASE):
            notes.append("- **Filtering Parameter Testing**:")
            notes.append("  - Test functions with inUse=true parameter - verify correct filtering")
            notes.append("  - Test functions with inUse=false parameter - verify all items shown")
            notes.append("  - Verify backward compatibility if parameter is optional")
        
        # General regression testing
        if notes:
            notes.append("- **Regression Testing**:")
            notes.append("  - Verify no regression in related features that use the modified code")
            notes.append("  - Test integration with other modules/components that interact with changed functionality")
            notes.append("  - Verify existing workflows continue to function correctly")
        
        # If no specific notes, provide context-aware general testing
        if not notes:
            notes.append("- **Functional Testing**:")
            if jira_summary:
                notes.append(f"  - Test the functionality described in Jira issue: {jira_summary[:100]}")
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
        
        # Behavioral Changes
        if diff:
            html_parts.append("<h2>Behavioral Changes</h2>")
            behavioral_changes = self._analyze_behavioral_changes(diff, change.files, change.description, jira_info)
            if behavioral_changes:
                html_parts.append("<table>")
                html_parts.append("<tr><th style='width: 30%;'>Aspect</th><th style='width: 35%;'>Before</th><th style='width: 35%;'>After</th></tr>")
                for aspect, before_behavior, after_behavior in behavioral_changes:
                    html_parts.append(f"<tr>")
                    html_parts.append(f'<td><strong>{self._escape_html(aspect)}</strong></td>')
                    html_parts.append(f'<td class="before">{self._escape_html(before_behavior)}</td>')
                    html_parts.append(f'<td class="after">{self._escape_html(after_behavior)}</td>')
                    html_parts.append(f"</tr>")
                html_parts.append("</table>")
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
        
        diff_lower = diff.lower()
        desc_lower = (description or "").lower()
        
        # Extract Jira context for better understanding
        jira_summary = ""
        jira_description = ""
        if jira_info:
            for issue_key, info in jira_info.items():
                jira_summary = (info.get('summary', '') or '').lower()
                jira_description = (info.get('description', '') or '').lower()
                break  # Use first issue for context
        
        # Combine all context
        all_context = f"{desc_lower} {jira_summary} {jira_description} {diff_lower}"
        
        # Analyze based on Jira issue context first
        if jira_info:
            for issue_key, info in jira_info.items():
                summary = info.get('summary', '').lower()
                issue_desc = str(info.get('description', '')).lower()
                
                # Collection time related issues
                if 'collection time' in summary or 'collection time' in issue_desc or 'collectiontime' in diff_lower:
                    if 'invalid value' in summary or 'invalid' in issue_desc:
                        behavioral_changes.append((
                            "Collection Time Column Display",
                            "Collection time column displayed 'Invalid value' for some orders, even when valid data existed",
                            "Collection time column now correctly displays actual collection time values. Invalid value message only appears when data is truly invalid"
                        ))
                    elif 'different values' in summary or 'values' in issue_desc:
                        behavioral_changes.append((
                            "Collection Time Value Handling",
                            "Collection time values were not consistently displayed or validated",
                            "Collection time values are now properly validated and displayed consistently across the orders list"
                        ))
                
                # Orders list related
                if 'orders list' in summary or 'order list' in issue_desc:
                    if 'column' in summary or 'column' in issue_desc:
                        behavioral_changes.append((
                            "Orders List Column Display",
                            "Orders list column showed incorrect or inconsistent values",
                            "Orders list column now displays correct and consistent values based on proper validation"
                        ))
                
                # Sample description related issues
                if 'sample description' in summary or 'sample description' in issue_desc or 'sample.*description' in diff_lower:
                    if 'save' in summary or 'save' in issue_desc or 'not saved' in summary or 'not saved' in issue_desc:
                        behavioral_changes.append((
                            "Sample Description Saving",
                            "Sample description was not being saved to the order, particularly in automation environment",
                            "Sample description is now properly saved to the order when entered, working correctly in all environments including automation"
                        ))
                    elif 'description' in summary and ('save' in summary or 'save' in issue_desc):
                        behavioral_changes.append((
                            "Sample Description Persistence",
                            "Sample description data was not persisted correctly when saved",
                            "Sample description is now correctly saved and persisted to the order database"
                        ))
                
                # Collection & Sample reception related
                if 'collection' in summary and 'sample' in summary:
                    if 'save' in summary or 'save' in issue_desc or 'not saved' in summary:
                        behavioral_changes.append((
                            "Collection Sample Data Saving",
                            "Sample-related data (description, reception info) was not being saved correctly during collection",
                            "Sample data is now properly saved during the collection and sample reception process"
                        ))
        
        # Analyze code patterns for behavioral changes
        # Function signature changes - new parameters
        if re.search(r'(\+\s*.*\([^)]*inuse|inuse\s*[,)])', diff, re.IGNORECASE):
            behavioral_changes.append((
                "Filtering Capability",
                "Functions did not support filtering by usage status",
                "Functions now support filtering by 'inUse' status parameter, allowing selective display of active items"
            ))
        
        # Validation method changes
        if 'isempty' in diff_lower and 'hasdate' in diff_lower:
            # Check if IsEmpty was replaced with HasDate
            if re.search(r'-\s*.*IsEmpty|-\s*.*isEmpty', diff) and re.search(r'\+\s*.*HasDate|\+\s*.*hasdate', diff):
                behavioral_changes.append((
                    "Date/Time Validation",
                    "Used generic IsEmpty() check which could incorrectly validate date/time fields",
                    "Now uses HasDate() for accurate date/time validation, ensuring proper handling of date fields"
                ))
        
        # Filter function additions
        if re.search(r'filteroutsharedremoved|filter.*removed.*user', diff_lower):
            behavioral_changes.append((
                "Removed Items Filtering",
                "Removed items (dashboards, orders, etc.) remained visible in lists and dropdowns",
                "Removed items are now automatically filtered out and do not appear in user-facing lists"
            ))
        
        # Collection time specific code changes
        if 'collectiontime' in diff_lower or 'collection_time' in diff_lower:
            # Check for validation improvements
            if re.search(r'-\s*.*invalid|-\s*.*Invalid', diff, re.IGNORECASE):
                behavioral_changes.append((
                    "Collection Time Validation",
                    "Collection time field showed 'Invalid value' incorrectly for valid data",
                    "Collection time validation logic improved to correctly identify valid vs invalid values"
                ))
            elif re.search(r'\+\s*.*hasdate|\+\s*.*HasDate', diff):
                behavioral_changes.append((
                    "Collection Time Display Logic",
                    "Collection time display logic did not properly check for valid date values",
                    "Collection time now uses proper date validation (HasDate) before display, preventing false 'Invalid value' messages"
                ))
        
        # User-specific filtering
        if re.search(r'current.*user|user.*filter|filter.*user', diff_lower):
            behavioral_changes.append((
                "User-Specific Content",
                "All items were shown to all users regardless of ownership or removal status",
                "Content is now filtered based on current user context, hiding items removed by the user"
            ))
        
        # List/display operations
        if 'list' in diff_lower and ('close' in diff_lower or 'open' in diff_lower):
            behavioral_changes.append((
                "List Management",
                "List operations and filtering were embedded in display logic",
                "List operations extracted to dedicated functions, improving maintainability and consistency"
            ))
        
        # Description-based analysis (if Jira context not available)
        if not behavioral_changes and description:
            # Extract key phrases from description
            if 'collection time' in desc_lower and 'column' in desc_lower:
                behavioral_changes.append((
                    "Collection Time Column",
                    "Collection time column displayed incorrect values or 'Invalid value' inappropriately",
                    "Collection time column now displays correct values with proper validation"
                ))
            elif 'remove' in desc_lower and ('dashboard' in desc_lower or 'item' in desc_lower):
                behavioral_changes.append((
                    "Item Removal",
                    "Removed items remained visible in user interfaces",
                    "Removed items are now properly hidden from user interfaces"
                ))
        
        # If still no changes detected, analyze diff structure
        if not behavioral_changes:
            diff_lines = diff.split('\n')
            added = sum(1 for line in diff_lines if line.startswith('+') and not line.startswith('+++'))
            removed = sum(1 for line in diff_lines if line.startswith('-') and not line.startswith('---'))
            
            # Look for function additions
            new_functions = len(re.findall(r'\+\s*(?:inline\s+)?(?:static\s+)?(?:const\s+)?\w+\s+\w+\s*\(', diff))
            if new_functions > 0:
                behavioral_changes.append((
                    "New Functionality",
                    "Previous implementation lacked this capability",
                    f"New functionality added with {new_functions} new function(s) to enhance system behavior"
                ))
            elif added > removed * 1.5:
                behavioral_changes.append((
                    "Feature Enhancement",
                    "Previous behavior with limited functionality",
                    "Enhanced functionality added to improve user experience and system capabilities"
                ))
            elif removed > added * 1.5:
                behavioral_changes.append((
                    "Code Optimization",
                    "Previous implementation contained redundant or unnecessary code",
                    "Code simplified and optimized, removing redundancy while maintaining functionality"
                ))
            else:
                behavioral_changes.append((
                    "Functionality Update",
                    "Previous behavior",
                    "Updated to improve accuracy, validation, or user experience based on requirements"
                ))
        
        return behavioral_changes
    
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

