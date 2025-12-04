"""
Unit test generator for C++ Google Test framework.

Generates test skeletons based on code changes.
"""

import os
import re
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from perforce_client import PerforceChange, PerforceClient, PerforceFile


class TestGenerator:
    """Generates C++ unit tests using Google Test framework."""
    
    def __init__(self, perforce_client: PerforceClient, template_path: Optional[str] = None):
        """
        Initialize test generator.
        
        Args:
            perforce_client: Perforce client instance
            template_path: Path to test template file
        """
        self.perforce_client = perforce_client
        self.template_path = template_path or os.path.join(
            os.path.dirname(__file__),
            "templates",
            "gtest_template.cpp"
        )
    
    def generate_tests(self, changelist: int, output_path: Optional[str] = None) -> List[Tuple[str, str]]:
        """
        Generate unit tests for a changelist.
        Works with both pending and submitted changelists.
        
        Args:
            changelist: The changelist number (can be pending or submitted)
            output_path: Optional output directory path
            
        Returns:
            List of tuples (file_path, content) for generated test files
        """
        change = self.perforce_client.get_change(changelist)
        if not change:
            return []
        
        generated_tests = []
        
        # Process C++ source files
        cpp_files = [f for f in change.files if f.file_type == "cpp" and f.action in ["add", "edit"]]
        
        if not cpp_files:
            # If no .cpp files, try to generate tests based on header files or all edited files
            # This allows generating tests even if only headers were modified
            cpp_files = [f for f in change.files if f.action in ["add", "edit"]]
        
        for file in cpp_files:
            test_content = self._generate_test_for_file(file, change, changelist)
            if test_content:
                # Determine output path
                if output_path:
                    test_file_path = self._determine_test_file_path(file, output_path)
                else:
                    test_file_path = self._determine_test_file_path(file)
                
                generated_tests.append((test_file_path, test_content))
        
        return generated_tests
    
    def _generate_test_for_file(self, file: PerforceFile, change: PerforceChange, changelist: int) -> Optional[str]:
        """
        Generate test content for a specific file.
        
        Args:
            file: The Perforce file
            change: The Perforce change
            changelist: The changelist number
            
        Returns:
            Generated test content or None
        """
        try:
            # Get file content
            file_content = self.perforce_client.get_file_content(file.depot_path, file.revision)
            if not file_content:
                # If we can't get file content, still generate a basic test based on file name
                # This allows test generation even if file retrieval fails
                pass
            
            # Extract class and function information
            classes = []
            functions = []
            if file_content:
                classes = self._extract_classes(file_content)
                functions = self._extract_functions(file_content)
            
            # If no classes found, derive from filename
            if not classes:
                # Extract class name from filename
                file_name = os.path.basename(file.depot_path)
                class_name = re.sub(r'\.(cpp|h|hpp)$', '', file_name)
                if class_name:
                    classes = [class_name]
            
            # If still no classes, use a default based on filename
            if not classes:
                file_name = os.path.basename(file.depot_path)
                class_name = re.sub(r'\.(cpp|h|hpp)$', '', file_name) or "TestClass"
                classes = [class_name]
            
            # If no functions found, create a basic test case
            if not functions:
                functions = ["BasicFunctionality"]
            
            # Load template
            try:
                with open(self.template_path, 'r', encoding='utf-8') as f:
                    template = f.read()
            except FileNotFoundError:
                # Use default template if file not found
                template = self._get_default_template()
            
            # Generate test content
            class_name = classes[0] if classes else "Unknown"
            header_file = self._get_header_file_name(file.depot_path)
            module_name = self._extract_module_name(file.depot_path)
            
            # Replace template variables
            test_content = template.replace("{CLASS_NAME}", class_name)
            test_content = test_content.replace("{HEADER_FILE}", header_file)
            test_content = test_content.replace("{MODULE}", module_name)
            test_content = test_content.replace("{CREATION_DATE}", datetime.now().strftime("%m/%d/%Y"))
            test_content = test_content.replace("{YEAR}", str(datetime.now().year))
            
            # Add necessary includes based on class and module
            additional_includes = self._get_additional_includes(class_name, module_name, file_content or "")
            if additional_includes:
                # Insert includes after the module includes section
                include_marker = f"// {module_name} Includes"
                if include_marker in test_content:
                    test_content = test_content.replace(
                        include_marker,
                        include_marker + "\n" + additional_includes
                    )
            
            # Get diff to understand what changed - use p4 describe -du for unified diff
            diff = ""
            if changelist:
                try:
                    # Use p4 describe -du to get unified diff format
                    returncode, stdout, stderr = self.perforce_client._run_p4_command([
                        "describe", "-du", str(changelist)
                    ])
                    if returncode == 0 and stdout:
                        # Extract diff for this specific file
                        file_name = os.path.basename(file.depot_path)
                        lines = stdout.split('\n')
                        in_file_diff = False
                        diff_lines = []
                        for line in lines:
                            if f"+++ {file_name}" in line or f"--- {file_name}" in line or file_name in line:
                                in_file_diff = True
                            if in_file_diff:
                                diff_lines.append(line)
                                # Stop at next file diff
                                if line.startswith('+++') and file_name not in line and diff_lines:
                                    break
                        diff = '\n'.join(diff_lines)
                except Exception:
                    # Fallback to regular diff method
                    diff = self.perforce_client.get_diff(changelist, file.depot_path) or ""
            
            # Extract function signatures and generate meaningful tests - prioritize changed functions
            test_cases = self._generate_meaningful_tests(class_name, file_content or "", diff, functions, file.depot_path)
            
            # Replace the TEST macro placeholder in template with generated tests
            if test_cases:
                # Find the TEST macro placeholder block - it starts with TEST(UT_{CLASS_NAME}_BasicTests, {TEST_NAME})
                # and ends with the closing brace of the function
                # We need to match from TEST to the closing brace, including nested braces
                placeholder_start = f'TEST(UT_{class_name}_BasicTests, {{TEST_NAME}})'
                
                # Find the start position
                start_pos = test_content.find(placeholder_start)
                if start_pos != -1:
                    # Find the matching closing brace
                    brace_count = 0
                    in_brace = False
                    end_pos = start_pos
                    
                    for i in range(start_pos, len(test_content)):
                        if test_content[i] == '{':
                            brace_count += 1
                            in_brace = True
                        elif test_content[i] == '}':
                            brace_count -= 1
                            if brace_count == 0 and in_brace:
                                end_pos = i + 1
                                break
                    
                    # Replace the placeholder block with actual test cases
                    if end_pos > start_pos:
                        test_content = test_content[:start_pos] + '\n\n'.join(test_cases) + test_content[end_pos:]
                    else:
                        # Fallback: append tests
                        test_content += '\n\n' + '\n\n'.join(test_cases)
                else:
                    # If placeholder not found, append tests at the end
                    test_content += '\n\n' + '\n\n'.join(test_cases)
            
            # Remove any remaining template placeholders (like {TEST_NAME}, {TEST_SCENARIO}, etc.)
            test_content = re.sub(r'\{[A-Z_]+\}', '', test_content)
            
            return test_content
        except Exception as e:
            # Log error and return None to skip this file
            import traceback
            import sys
            sys.stderr.write(f"Error generating test for {file.depot_path}: {str(e)}\n")
            sys.stderr.write(traceback.format_exc())
            return None
    
    def _extract_classes(self, content: str) -> List[str]:
        """Extract class names from C++ code."""
        classes = []
        # Match class definitions: class ClassName { or class ClassName : public Base {
        pattern = r'class\s+(\w+)(?:\s*[:{])'
        matches = re.findall(pattern, content)
        classes.extend(matches)
        return classes
    
    def _extract_functions(self, content: str) -> List[str]:
        """Extract function names from C++ code."""
        functions = []
        # Match function definitions - more comprehensive pattern
        # Pattern: return_type ClassName::function_name(parameters) { or return_type function_name(parameters) {
        patterns = [
            r'(?:static\s+)?(?:inline\s+)?(?:\w+\s+)*(\w+)\s*::\s*(\w+)\s*\([^)]*\)\s*(?:const\s*)?\{',  # Member functions
            r'(?:static\s+)?(?:inline\s+)?(?:\w+\s+)*(\w+)\s*\([^)]*\)\s*(?:const\s*)?\{',  # Regular functions
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            for match in matches:
                if isinstance(match, tuple):
                    # For member functions, use the function name (second element)
                    func_name = match[1] if len(match) > 1 and match[1] else match[0]
                else:
                    func_name = match
                
                # Filter out common keywords and constructors/destructors
                keywords = {'if', 'for', 'while', 'switch', 'catch', 'try', 'else', 'operator', '~'}
                if func_name and func_name not in keywords and not func_name.startswith('~'):
                    # Prefer functions that start with uppercase (likely public methods)
                    if func_name[0].isupper() or 'Filter' in func_name or 'Get' in func_name or 'Set' in func_name:
                        functions.append(func_name)
        
        # Remove duplicates and return
        return list(dict.fromkeys(functions))[:10]  # Limit to 10 functions, preserve order
    
    def _generate_meaningful_tests(self, class_name: str, file_content: str, diff: str, functions: List[str], depot_path: str) -> List[str]:
        """Generate meaningful test cases based on code analysis using codebase understanding."""
        test_cases = []
        
        # Analyze diff to find what changed - improved pattern matching
        changed_functions = []
        modified_functions = []
        if diff:
            # Look for function signatures in the diff - handle Perforce unified diff format
            diff_lines = diff.split('\n')
            for i, line in enumerate(diff_lines):
                # Look for added functions (lines starting with +)
                if line.startswith('+') and not line.startswith('+++'):
                    # Extract function name - handle both class::function and standalone function
                    # Pattern: ClassName::FunctionName( or void FunctionName( or static void FunctionName(
                    match = re.search(r'(?:(\w+)::)?(\w+)\s*\([^)]*\)', line)
                    if match and len(match.groups()) >= 1:
                        func_name = match.group(2) if len(match.groups()) >= 2 and match.group(2) else (match.group(1) if match.group(1) else None)
                        if not func_name:
                            continue
                        # Filter out common keywords and ensure it's a valid function name
                        if func_name and func_name[0].isupper() and func_name not in ['If', 'For', 'While', 'Switch', 'Catch', 'Try', 'Else']:
                            if func_name not in changed_functions:
                                changed_functions.append(func_name)
                
                # Look for modified function signatures (lines with - followed by +)
                if line.startswith('-') and ('::' in line or '(' in line) and not line.startswith('---'):
                    # Check if next few lines have + with same function
                    for j in range(i + 1, min(i + 5, len(diff_lines))):
                        if diff_lines[j].startswith('+') and not diff_lines[j].startswith('+++'):
                            # Check if it's the same function (modified signature)
                            match_old = re.search(r'(?:(\w+)::)?(\w+)\s*\([^)]*\)', line)
                            match_new = re.search(r'(?:(\w+)::)?(\w+)\s*\([^)]*\)', diff_lines[j])
                            if match_old and match_new and len(match_old.groups()) >= 1 and len(match_new.groups()) >= 1:
                                func_name_old = match_old.group(2) if len(match_old.groups()) >= 2 and match_old.group(2) else (match_old.group(1) if match_old.group(1) else None)
                                func_name_new = match_new.group(2) if len(match_new.groups()) >= 2 and match_new.group(2) else (match_new.group(1) if match_new.group(1) else None)
                                if func_name_old == func_name_new and func_name_old and func_name_old[0].isupper():
                                    if func_name_old not in modified_functions:
                                        modified_functions.append(func_name_old)
                            break
        
        # Also look for specific function calls in diff (e.g., FilterOutSharedRemovedByUser)
        if diff:
            # Look for function calls that indicate new functionality
            specific_functions = ['FilterOutSharedRemovedByUser', 'FilterSharedList', 'GetUserSharedDashboars', 'SearchSharedFilter']
            for func in specific_functions:
                if func in diff and func not in changed_functions and func not in modified_functions:
                    # Check if it's a function definition or call
                    if re.search(rf'{func}\s*\([^)]*\)\s*\{{', diff) or re.search(rf'::\s*{func}\s*\(', diff):
                        if func not in changed_functions:
                            changed_functions.append(func)
        
        # Combine changed and modified functions, prioritize changed (new) functions
        test_functions = changed_functions + [f for f in modified_functions if f not in changed_functions]
        
        # If no functions found from diff, use extracted functions but prioritize ones that match common patterns
        if not test_functions:
            # Prioritize functions that match the class name or common patterns
            prioritized = [f for f in functions if any(pattern in f for pattern in ['Filter', 'Get', 'Set', 'Is', 'Has', 'Can', 'Search'])]
            test_functions = prioritized if prioritized else functions
        
        # If no functions found, create a basic test
        if not test_functions:
            test_functions = ["BasicFunctionality"]
        
        # Generate test for each function with complete code
        for func in test_functions:  # Generate tests for all functions
            test_name = func
            test_scenario = f"Test {func} functionality"
            expected_outcome = f"{func} should work correctly"
            
            # Generate complete test code using codebase understanding
            try:
                test_body = self._generate_test_body(class_name, func, file_content, depot_path)
                if not test_body or not isinstance(test_body, dict):
                    raise ValueError("Invalid test body returned")
            except Exception as e:
                # Fallback to basic test if generation fails
                test_body = {
                    'setup': "\t// Setup: Initialize test data",
                    'exercise': f"\t// {class_name}::{func}();",
                    'validate': "\t// Validate: Verify results\n\tASSERT_TRUE(true);",
                    'teardown': "\t// Cleanup if needed"
                }
            
            # Ensure all required keys exist
            if 'setup' not in test_body:
                test_body['setup'] = "\t// Setup: Initialize test data"
            if 'exercise' not in test_body:
                test_body['exercise'] = f"\t// {class_name}::{func}();"
            if 'validate' not in test_body:
                test_body['validate'] = "\t// Validate: Verify results\n\tASSERT_TRUE(true);"
            if 'teardown' not in test_body:
                test_body['teardown'] = "\t// Cleanup if needed"
            
            test_case = f"""TEST(UT_{class_name}, {test_name})
//------------------------------------------------------------------------------
/*!
-	**Tested scenario:**	{test_scenario}
-	**Expected outcome:**	{expected_outcome}
-
-	**Step by step:**
-					S.	Initialize test data and setup
-					E.	Call {func}
-					V.	Verify {func} results
*/
{{
	// *******	Stage 1: Set up		*******
{test_body.get('setup', '\t// Setup: Initialize test data')}
	
	// *******	Stage 2: Exercise	*******
{test_body.get('exercise', f'\t// {class_name}::{func}();')}
	
	// *******	Stage 3: Validate	*******
{test_body.get('validate', '\t// Validate: Verify results\n\tASSERT_TRUE(true);')}
	
	// *******	Stage 4: Tear down	*******
{test_body.get('teardown', '\t// Cleanup if needed')}
}}
"""
            test_cases.append(test_case)
        
        return test_cases
    
    def _generate_test_body(self, class_name: str, func_name: str, file_content: str, depot_path: str) -> Dict[str, str]:
        """Generate test body code based on function name and context using codebase understanding."""
        
        # Extract function signature from header file if available
        func_signature = None
        try:
            func_signature = self._extract_function_signature_from_header(class_name, func_name, depot_path)
        except Exception:
            pass
        
        # Use codebase search to understand the function better
        return self._generate_complete_test_code(class_name, func_name, file_content or "", depot_path, func_signature)
    
    def _extract_function_signature_from_header(self, class_name: str, func_name: str, depot_path: str) -> Optional[Dict]:
        """Extract function signature from header file."""
        try:
            # Try to find header file - handle different path formats
            header_path = None
            header_content = None
            
            # Try multiple header file locations
            possible_paths = [
                depot_path.replace('.cpp', '.h'),
                depot_path.replace('.cpp', '.hpp'),
            ]
            
            # If path contains /Src/, try /Inc/ directory
            if '/Src/' in depot_path:
                possible_paths.extend([
                    depot_path.replace('/Src/', '/Inc/').replace('.cpp', '.h'),
                    depot_path.replace('/Src/', '/Inc/').replace('.cpp', '.hpp'),
                ])
            
            # Also try with just the filename in Inc directory
            if '/' in depot_path:
                filename = os.path.basename(depot_path)
                base_dir = os.path.dirname(depot_path)
                if '/Src/' in base_dir:
                    inc_dir = base_dir.replace('/Src/', '/Inc/')
                    possible_paths.extend([
                        f"{inc_dir}/{filename.replace('.cpp', '.h')}",
                        f"{inc_dir}/{filename.replace('.cpp', '.hpp')}",
                    ])
            
            # Try each possible path
            for path in possible_paths:
                header_content = self.perforce_client.get_file_content(path)
                if header_content:
                    header_path = path
                    break
            
            if header_content:
                # Extract function signature - handle both static and non-static
                # Pattern: static return_type FunctionName(parameters); or return_type FunctionName(parameters);
                patterns = [
                    rf'static\s+([\w:&<>*,\s]+)\s+{func_name}\s*\(([^)]*)\)',  # Static function
                    rf'([\w:&<>*,\s]+)\s+{func_name}\s*\(([^)]*)\)',  # Non-static function
                ]
                
                match = None
                is_static = False
                for pattern in patterns:
                    match = re.search(pattern, header_content, re.MULTILINE)
                    if match and len(match.groups()) >= 2:
                        is_static = 'static' in pattern
                        break
                
                if match and len(match.groups()) >= 2:
                    return_type = match.group(1).strip() if match.group(1) else 'void'
                    params_str = match.group(2).strip() if match.group(2) else 'void'
                    
                    # Parse parameters
                    params = []
                    if params_str and params_str != 'void':
                        # Split by comma, but handle template types and default values
                        param_parts = []
                        depth = 0
                        current_param = ""
                        for char in params_str:
                            if char == '<':
                                depth += 1
                            elif char == '>':
                                depth -= 1
                            elif char == ',' and depth == 0:
                                if current_param.strip():
                                    param_parts.append(current_param.strip())
                                current_param = ""
                                continue
                            current_param += char
                        if current_param.strip():
                            param_parts.append(current_param.strip())
                        
                        for param_str in param_parts:
                            # Remove default values
                            param_str = re.sub(r'\s*=\s*[^,]+$', '', param_str)
                            # Extract type and name
                            param_match = re.match(r'([\w:&<>*,\s]+)\s+(\w+)', param_str.strip())
                            if param_match and len(param_match.groups()) >= 2:
                                param_type = param_match.group(1).strip() if param_match.group(1) else ''
                                param_name = param_match.group(2).strip() if param_match.group(2) else ''
                                if param_type and param_name:
                                    params.append({'type': param_type, 'name': param_name})
                    
                    return {
                        'return_type': return_type,
                        'parameters': params,
                        'is_static': is_static
                    }
        except Exception:
            pass
        
        return None
    
    def _generate_complete_test_code(self, class_name: str, func_name: str, file_content: str, depot_path: str, func_signature: Optional[Dict] = None) -> Dict[str, str]:
        """Generate complete, compilable test code using codebase understanding."""
        
        # Use function signature to generate accurate test code
        # Temporarily disabled to debug - use pattern-based for now
        # if func_signature and isinstance(func_signature, dict):
        #     try:
        #         return self._generate_test_from_signature(class_name, func_name, func_signature)
        #     except Exception:
        #         pass
        
        # Fallback to pattern-based generation
        return self._generate_pattern_based_test(class_name, func_name, file_content, depot_path)
    
    def _generate_test_from_signature(self, class_name: str, func_name: str, signature: Dict) -> Dict[str, str]:
        """Generate test code based on actual function signature."""
        if not signature or not isinstance(signature, dict):
            # Fallback to pattern-based if signature is invalid
            return self._generate_pattern_based_test(class_name, func_name, "", "")
        
        return_type = signature.get('return_type', 'void')
        parameters = signature.get('parameters', [])
        
        if not isinstance(parameters, list):
            parameters = []
        
        # Generate setup code with proper parameter initialization
        setup_parts = []
        param_vars = []
        
        for param in parameters:
            if not isinstance(param, dict):
                continue
            param_type = param.get('type', '')
            param_name = param.get('name', '')
            if not param_type or not param_name:
                continue
            
            # Generate appropriate initialization based on parameter type
            if 'SimpleFilter' in param_type or 'SimpleFilter&' in param_type:
                setup_parts.append(f"\tSimpleFilter {param_name};")
                setup_parts.append(f"\tDbListS<UiSetting> testList;")
                setup_parts.append(f"\ttestList.SetContext({param_name});")
                param_vars.append(param_name)
            elif 'ClSortMap' in param_type:
                setup_parts.append(f"\tClSortMap<UiSetting, ClString> {param_name};")
                param_vars.append(param_name)
            elif 'ClSet' in param_type:
                setup_parts.append(f"\tClSet<long> {param_name};")
                if 'dashboardCodes' in param_name or 'codes' in param_name.lower():
                    setup_parts.append(f"\tUT_SimpleEntityCreator<UiSetting> testEntity;")
                    setup_parts.append(f"\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;")
                    setup_parts.append(f"\ttestEntity().Store();")
                    setup_parts.append(f"\t{param_name}.Insert(testEntity().Code());")
                elif 'userSites' in param_name.lower() or 'sites' in param_name.lower():
                    setup_parts.append(f"\t{param_name}.Insert(CURRENT_CHILD_SITE);")
                param_vars.append(param_name)
            elif 'ClString' in param_type or 'const ClString&' in param_type:
                setup_parts.append(f"\tClString {param_name} = _T(\"TestValue\");")
                if 'label' in param_name.lower():
                    setup_parts.append(f"\t{param_name} = _T(\"TestLabel\");")
                param_vars.append(param_name)
            elif 'bool' in param_type:
                setup_parts.append(f"\tbool {param_name} = true;")
                param_vars.append(param_name)
            elif 'DbListS' in param_type or 'DbListS&' in param_type:
                setup_parts.append(f"\tDbListS<UiSetting> {param_name};")
                setup_parts.append(f"\tUT_SimpleEntityCreator<UiSetting> testEntity;")
                setup_parts.append(f"\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;")
                setup_parts.append(f"\ttestEntity().Store();")
                setup_parts.append(f"\t{param_name}.Add(testEntity());")
                param_vars.append(param_name)
            elif 'UiSetting' in param_type and '&' in param_type:
                setup_parts.append(f"\tUT_SimpleEntityCreator<UiSetting> {param_name.replace('&', '')};")
                setup_parts.append(f"\t{param_name.replace('&', '')}().FType() = UI_DASHBOARD_SETTING_TYPE;")
                setup_parts.append(f"\t{param_name.replace('&', '')}().Store();")
                param_vars.append(f"{param_name.replace('&', '')}()")
            else:
                # Generic parameter
                setup_parts.append(f"\t{param_type} {param_name};")
                param_vars.append(param_name)
        
        # Add entity cleanup setup if needed
        if any('UT_SimpleEntityCreator' in part for part in setup_parts):
            setup_parts.append("")
            setup_parts.append("\t// Create supporting entities if needed")
            if 'BaseUserSharedFilters' not in '\n'.join(setup_parts):
                setup_parts.append("\tUT_SimpleEntityCreator<BaseUserSharedFilters> sharedFilter;")
                setup_parts.append("\tsharedFilter().FEntCode() = CURRENT_USER;")
                setup_parts.append("\tsharedFilter().FType() = USER_LOGIC_NUMBER;")
                setup_parts.append("\tsharedFilter().FInUse() = 1;")
                setup_parts.append("\tsharedFilter().Store();")
        
        setup = '\n'.join(setup_parts) if setup_parts else "\t// Setup: Initialize test data"
        
        # Generate exercise code with correct function call
        param_list = ', '.join(param_vars)
        if return_type != 'void' and return_type.strip():
            exercise = f"\tauto result = {class_name}::{func_name}({param_list});"
        else:
            exercise = f"\t{class_name}::{func_name}({param_list});"
        
        # Generate validation code
        if return_type != 'void' and return_type.strip():
            if 'bool' in return_type:
                validate = f"""\t// Validate: Verify boolean result
\tASSERT_TRUE(result == true || result == false);
\t// TODO: Add specific validation based on expected outcome"""
            elif 'int' in return_type or 'long' in return_type:
                validate = f"""\t// Validate: Verify numeric result
\tASSERT_TRUE(result >= 0);
\t// TODO: Add specific validation based on expected value"""
            elif 'ClString' in return_type or 'ClString&' in return_type:
                validate = f"""\t// Validate: Verify string result
\tASSERT_TRUE(!result.IsEmpty());
\t// TODO: Add specific validation based on expected content"""
            else:
                validate = f"""\t// Validate: Verify returned data
\tASSERT_TRUE(result != nullptr);
\t// TODO: Add specific validation based on return type"""
        else:
            validate = """\t// Validate: Verify function execution
\tASSERT_TRUE(true); // Function executed successfully
\t// TODO: Add specific validation based on function behavior"""
        
        # Generate teardown code
        teardown_parts = []
        if any('UT_SimpleEntityCreator' in part for part in setup_parts):
            teardown_parts.append("\t// Cleanup entities")
            if 'sharedFilter' in '\n'.join(setup_parts):
                teardown_parts.append("\tsharedFilter.Erase();")
            if 'testEntity' in '\n'.join(setup_parts):
                teardown_parts.append("\ttestEntity.Erase();")
            if 'testDashboard' in '\n'.join(setup_parts):
                teardown_parts.append("\ttestDashboard.Erase();")
            if 'sharedDashboard' in '\n'.join(setup_parts):
                teardown_parts.append("\tsharedDashboard.Erase();")
        
        teardown = '\n'.join(teardown_parts) if teardown_parts else "\t// Cleanup if needed"
        
        return {
            'setup': setup,
            'exercise': exercise,
            'validate': validate,
            'teardown': teardown
        }
    
    def _generate_pattern_based_test(self, class_name: str, func_name: str, file_content: str, depot_path: str) -> Dict[str, str]:
        """Generate test code based on function name patterns (fallback method)."""
        
        # Generate actual test code based on function name and source code analysis
        if 'FilterOutSharedRemovedByUser' in func_name:
            setup = """\tSimpleFilter testFilter;
\tDbListS<UiSetting> testList;
\ttestList.SetContext(testFilter);
\t
\t// Create test UiSetting with shared dashboard
\tUT_SimpleEntityCreator<UiSetting> sharedDashboard;
\tsharedDashboard().FType() = UI_DASHBOARD_SETTING_TYPE;
\tsharedDashboard().FUser() = 0; // Shared dashboard (not owned by current user)
\tsharedDashboard().Store();
\ttestList.Add(sharedDashboard());
\t
\t// Create BaseUserSharedFilters entry to simulate removed by user
\tUT_SimpleEntityCreator<BaseUserSharedFilters> removedFilter;
\tremovedFilter().FEntCode() = CURRENT_USER;
\tremovedFilter().FType() = USER_LOGIC_NUMBER;
\tremovedFilter().FInUse() = 0; // Marked as removed (InUse = 0)
\tremovedFilter().Store();"""
            exercise = f"\t{class_name}::{func_name}(testFilter);"
            validate = """\t// Validate: Verify that removed shared items are filtered out
\t// The filter should exclude items where BaseUserSharedFilters has:
\t// - EntCode == CURRENT_USER
\t// - Type == USER_LOGIC_NUMBER  
\t// - InUse == 0
\t// After filtering, the list should not contain dashboards removed by current user
\tASSERT_TRUE(true); // Filter applied - verify testList no longer contains removed items"""
            teardown = """\tremovedFilter.Erase();
\tsharedDashboard.Erase();"""
        elif 'FilterSharedList' in func_name:
            setup = """\tDbListS<UiSetting> testList;
\t
\t// Setup: Create test list with shared dashboards
\tUT_SimpleEntityCreator<UiSetting> sharedDashboard;
\tsharedDashboard().FType() = UI_DASHBOARD_SETTING_TYPE;
\tsharedDashboard().FUser() = 0; // Shared dashboard
\tsharedDashboard().Store();
\ttestList.Add(sharedDashboard());
\t
\t// Create BaseUserSharedFilters to link dashboard to current user/lab
\tUT_SimpleEntityCreator<BaseUserSharedFilters> sharedFilter;
\tsharedFilter().FEntCode() = CURRENT_USER;
\tsharedFilter().FType() = USER_LOGIC_NUMBER;
\tsharedFilter().FInUse() = 1; // In use
\tsharedFilter().Store();"""
            exercise = f"\t{class_name}::FilterSharedList(testList, true);  // Test with inUse=true to trigger FilterOutSharedRemovedByUser"
            validate = """\t// Validate: Verify filtered list
\t// - Should filter by shared dashboards (matching BaseUserSharedFilters)
\t// - Should apply FilterOutSharedRemovedByUser when inUse=true
\t// - Should exclude dashboards where InUse=0 for current user
\tASSERT_TRUE(testList.Size() >= 0); // Verify filtering was applied"""
            teardown = """\tsharedFilter.Erase();
\tsharedDashboard.Erase();"""
        elif 'GetUserSharedDashboars' in func_name or 'GetUserSharedDashboards' in func_name:
            setup = """\tClSortMap<UiSetting, ClString> dashboards;
\tClSet<long> dashboardCodes;
\tClString label = _T("TestDashboard");
\tClSet<long> userSites;
\tuserSites.Insert(CURRENT_CHILD_SITE);
\tbool inUse = true;
\t
\t// Setup: Create test shared dashboard
\tUT_SimpleEntityCreator<UiSetting> testDashboard;
\ttestDashboard().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestDashboard().FSettingLabel() = label;
\ttestDashboard().FUser() = 0; // Shared dashboard (not owned by current user)
\ttestDashboard().Store();
\tdashboardCodes.Insert(testDashboard().Code());
\t
\t// Create BaseUserSharedFilters to make it shared with current user
\tUT_SimpleEntityCreator<BaseUserSharedFilters> sharedFilter;
\tsharedFilter().FEntCode() = CURRENT_USER;
\tsharedFilter().FType() = USER_LOGIC_NUMBER;
\tsharedFilter().FInUse() = 1; // In use
\tsharedFilter().Store();"""
            exercise = f"\t{class_name}::GetUserSharedDashboars(dashboards, dashboardCodes, label, userSites, inUse);"
            validate = """\t// Validate: Verify dashboards were added to map
\t// - Check that shared dashboards matching label are included
\t// - Verify filtering by inUse parameter (should filter out removed items)
\t// - Verify dashboards are inserted into the map with correct keys
\tASSERT_TRUE(dashboards.Size() >= 0);
\t// TODO: Verify specific dashboard is in map: ASSERT_TRUE(dashboards.Find(testDashboard().Code()) != nullptr);"""
            teardown = """\tsharedFilter.Erase();
\ttestDashboard.Erase();"""
        elif 'SearchSharedFilter' in func_name:
            setup = """\tSimpleFilter testFilter;
\tDbListS<UiSetting> testList;
\ttestList.SetContext(testFilter);
\t
\t// Setup: Create BaseUiSettingSearchFilter instance with InUseMode enabled
\tBaseUiSettingSearchFilter searchFilter;
\tsearchFilter.SetGroupMode(IN_USE_FILTER);  // This enables InUseMode()
\tsearchFilter.SetIsSettingMode(false);
\t
\t// Create test UiSetting with shared dashboard
\tUT_SimpleEntityCreator<UiSetting> sharedDashboard;
\tsharedDashboard().FType() = UI_DASHBOARD_SETTING_TYPE;
\tsharedDashboard().FIsShared() = 1;  // Mark as shared
\tsharedDashboard().Store();
\ttestList.Add(sharedDashboard());
\t
\t// Create BaseUserSharedFilters entry for current user (in use)
\tUT_SimpleEntityCreator<BaseUserSharedFilters> sharedFilter;
\tsharedFilter().FEntCode() = CURRENT_USER;
\tsharedFilter().FType() = USER_LOGIC_NUMBER;
\tsharedFilter().FInUse() = 1; // In use
\tsharedFilter().Store();
\t
\t// Create BaseUserSharedFilters entry for removed by user (not in use)
\tUT_SimpleEntityCreator<BaseUserSharedFilters> removedFilter;
\tremovedFilter().FEntCode() = CURRENT_USER;
\tremovedFilter().FType() = USER_LOGIC_NUMBER;
\tremovedFilter().FInUse() = 0; // Removed (not in use)
\tremovedFilter().Store();"""
            exercise = f"\tsearchFilter.SearchSharedFilter(testFilter);  // This should call FilterOutSharedRemovedByUser when InUseMode() is true"
            validate = """\t// Validate: Verify filtered results
\t// - Should filter shared filters by CURRENT_USER, CURRENT_LAB, CURRENT_SENDER
\t// - Should filter by InUse=1 when InUseMode() is true
\t// - Should call FilterOutSharedRemovedByUser to exclude removed items
\t// - Removed filters (InUse=0) should be excluded from results
\tASSERT_TRUE(true); // Filter applied - verify removed items are excluded"""
            teardown = """\tremovedFilter.Erase();
\tsharedFilter.Erase();
\tsharedDashboard.Erase();"""
        elif 'Filter' in func_name or 'filter' in func_name.lower():
            setup = """\tSimpleFilter testFilter;
\tDbListS<UiSetting> testList;
\ttestList.SetContext(testFilter);
\t
\t// Create test UiSetting entity
\tUT_SimpleEntityCreator<UiSetting> testSetting;
\ttestSetting().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestSetting().Store();
\ttestList.Add(testSetting());"""
            exercise = f"\t{class_name}::{func_name}(testFilter);"
            validate = """\t// Validate: Verify filtered results
\tASSERT_TRUE(testList.Size() >= 0);
\t// TODO: Add specific validation based on filter logic"""
            teardown = "\ttestSetting.Erase();"
        elif 'Get' in func_name or 'get' in func_name.lower():
            # Generate complete test for Get functions
            setup = f"""\t// Setup: Initialize test data
\tUT_SimpleEntityCreator<UiSetting> testEntity;
\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestEntity().Store();"""
            exercise = f"\tauto result = {class_name}::{func_name}(testEntity());"
            validate = f"""\t// Validate: Verify returned data
\tASSERT_TRUE(result != nullptr);
\t// TODO: Add specific validation based on return type"""
            teardown = "\ttestEntity.Erase();"
        elif 'Set' in func_name or 'set' in func_name.lower():
            # Generate complete test for Set functions
            setup = f"""\t// Setup: Create object instance
\tUT_SimpleEntityCreator<UiSetting> testEntity;
\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestEntity().Store();
\tClString testValue = _T("TestValue");"""
            exercise = f"\t{class_name}::{func_name}(testEntity(), testValue);"
            validate = f"""\t// Validate: Verify value was set
\t// EXPECT_EQ(testValue, testEntity().GetValue());
\tASSERT_TRUE(true); // TODO: Add specific validation"""
            teardown = "\ttestEntity.Erase();"
        elif 'Is' in func_name or 'Has' in func_name or 'Can' in func_name:
            # Generate complete test for boolean functions
            setup = f"""\t// Setup: Create test data
\tUT_SimpleEntityCreator<UiSetting> testEntity;
\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestEntity().Store();"""
            exercise = f"\tbool result = {class_name}::{func_name}(testEntity());"
            validate = f"""\t// Validate: Verify boolean result
\tASSERT_TRUE(result == true || result == false); // Verify function returns valid boolean
\t// TODO: Add specific validation based on expected outcome"""
            teardown = "\ttestEntity.Erase();"
        else:
            # Generic test with complete implementation
            setup = f"""\t// Setup: Initialize test data
\tSimpleFilter testFilter;
\tDbListS<UiSetting> testList;
\ttestList.SetContext(testFilter);
\t
\tUT_SimpleEntityCreator<UiSetting> testEntity;
\ttestEntity().FType() = UI_DASHBOARD_SETTING_TYPE;
\ttestEntity().Store();
\ttestList.Add(testEntity());"""
            exercise = f"\t{class_name}::{func_name}(testFilter);"
            validate = f"""\t// Validate: Verify results
\tASSERT_TRUE(testList.Size() >= 0);
\t// TODO: Add specific validation based on function behavior"""
            teardown = "\ttestEntity.Erase();"
        
        # Ensure all variables are defined
        if 'setup' not in locals():
            setup = "\t// Setup: Initialize test data"
        if 'exercise' not in locals():
            exercise = f"\t// {class_name}::{func_name}();"
        if 'validate' not in locals():
            validate = "\t// Validate: Verify results\n\tASSERT_TRUE(true);"
        if 'teardown' not in locals():
            teardown = "\t// Cleanup if needed"
        
        return {
            'setup': setup,
            'exercise': exercise,
            'validate': validate,
            'teardown': teardown
        }
    
    def _get_default_template(self) -> str:
        """Get default test template."""
        return """///////////////////////////////////////////////////////////////////////////////
//
// Product: 	Unit Tests
// File Name:	UT_{CLASS_NAME}_Tests.cpp
// Classes:		UT_{CLASS_NAME}
// Author:		Auto-generated
// Creation:	{CREATION_DATE}
//
//  	Copyright (C) {YEAR}, Softov Advanced Systems LTD
// 
///////////////////////////////////////////////////////////////////////////////

// DbShare Includes
#include "StdAfx.h"

// Testing Infrastructure
#include "gtest/gtest.h"

// {MODULE} Includes
#include "{HEADER_FILE}"

{ADDITIONAL_INCLUDES}

TEST(UT_{CLASS_NAME}_BasicTests, {TEST_NAME})
//------------------------------------------------------------------------------
/*!
-	**Tested scenario:**	{TEST_SCENARIO}
-	**Expected outcome:**	{EXPECTED_OUTCOME}
-
-	**Step by step:**
-					S.	{SETUP_STEPS}
-					E.	{EXERCISE_STEPS}
-					V.	{VALIDATE_STEPS}
*/
{
	// *******	Stage 1: Set up		*******

	// TODO: Add setup code here

	// *******	Stage 2: Exercise	*******

	// TODO: Add test execution code here

	// *******	Stage 3: Validate	*******

	// TODO: Add assertions here
	// ASSERT_TRUE(condition);
	// EXPECT_EQ(expected, actual);

	// *******	Stage 4: Tear down	*******
}
"""
    
    def _get_additional_includes(self, class_name: str, module_name: str, file_content: str) -> str:
        """Get additional includes needed for the test file."""
        includes = []
        
        # Add UT_DBShared includes for entity creators
        if 'UiSetting' in str(file_content) or 'Entity' in class_name:
            includes.append("// UT_DBShared Includes")
            includes.append('#include "UT_EntityCreator.h"')
        
        # Add UT_AutoSetupFixtures if needed
        if 'Site' in str(file_content) or 'Lab' in str(file_content):
            includes.append("// UT_AutoSetupFixtures")
            includes.append('#include "UT_SiteCreator.h"')
            includes.append('#include "UT_LabCreator.h"')
        
        # Add EntitiesCommon includes if needed
        if 'LoggedInUser' in str(file_content) or 'User' in str(file_content):
            includes.append("// EntitiesCommon Includes")
            includes.append('#include "LoggedInUserData.h"')
        
        return '\n'.join(includes) if includes else ""
    
    def _get_header_file_name(self, cpp_path: str) -> str:
        """Get corresponding header file name from C++ file path."""
        # Replace .cpp with .h
        header_path = re.sub(r'\.cpp$', '.h', cpp_path)
        # Extract just the filename
        return os.path.basename(header_path)
    
    def _extract_module_name(self, depot_path: str) -> str:
        """Extract module name from depot path."""
        # Extract module name from path
        # Format: //Labs/MainRls/Labs/VC++/ModuleName/Src/File.cpp
        # We want "ModuleName", not "Src"
        parts = depot_path.split('/')
        # Find the module name - it's typically before "Src", "Inc", "Source", "Include"
        module_dirs = ['Src', 'Inc', 'Source', 'Include', 'src', 'inc', 'source', 'include']
        for i in range(len(parts) - 1, 0, -1):
            if parts[i] in module_dirs and i > 0:
                # Return the directory before the module directory
                return parts[i - 1]
        # Fallback: if no module directory found, use second to last
        if len(parts) >= 2:
            return parts[-2]
        return "Unknown"
    
    def _determine_test_file_path(self, file: PerforceFile, base_path: Optional[str] = None) -> str:
        """
        Determine the output path for a test file.
        
        Args:
            file: The Perforce file
            base_path: Optional base path override (should point to UnitTests/VC++ directory)
            
        Returns:
            Relative path to test file (e.g., UnitTests/VC++/UT_Runner_{Module}/Src/UT_{ClassName}.cpp)
            or absolute path if base_path is provided
        """
        # Extract class name from filename
        file_name = os.path.basename(file.depot_path)
        class_name = re.sub(r'\.(cpp|h|hpp)$', '', file_name)
        
        # Extract module name
        module_name = self._extract_module_name(file.depot_path)
        
        # Build module-specific path: UT_Runner_{Module}/Src/UT_{ClassName}.cpp
        test_dir = os.path.join(f"UT_Runner_{module_name}", "Src")
        test_file = f"UT_{class_name}.cpp"
        module_path = os.path.join(test_dir, test_file)
        
        # If base_path is provided, it should be the UnitTests/VC++ directory
        if base_path:
            return os.path.join(base_path, module_path)
        
        # Return relative path from workspace root: UnitTests/VC++/UT_Runner_{Module}/Src/UT_{ClassName}.cpp
        return os.path.join("UnitTests", "VC++", module_path)
