"""
Behavior classifier for converting code changes into meaningful QA/Product descriptions.

Maps raw change events to user-visible behavior changes.
"""

import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class BehaviorType(Enum):
    """Types of behavior changes."""
    VALIDATION = "validation"
    FILTERING = "filtering"
    PERSISTENCE = "persistence"
    PERFORMANCE = "performance"
    UI_VISIBLE = "ui_visible"
    SECURITY = "security"
    LOGIC = "logic"
    API = "api"


@dataclass
class BehaviorModel:
    """Represents a behavior change model."""
    behavior_type: BehaviorType
    before_description: str
    after_description: str
    impact_areas: List[str]
    affected_functions: List[str]
    jira_reference: Optional[str] = None
    severity: str = "medium"  # low, medium, high, critical


@dataclass
class UIChange:
    """Represents a UI-visible change."""
    change_type: str  # display, column, filter, error_message, form_field
    component: str
    before_behavior: str
    after_behavior: str
    affected_screens: List[str]


@dataclass
class ImpactScore:
    """Represents impact assessment."""
    severity: str
    affected_users: str  # none, few, many, all
    risk_level: str  # low, medium, high
    affected_areas: List[str]


class BehaviorClassifier:
    """Classifies code changes into meaningful behavior descriptions."""
    
    def __init__(self):
        """Initialize the behavior classifier."""
        # Pattern mappings for behavior detection
        self.validation_patterns = [
            (r'IsEmpty\(\)', r'HasDate\(\)', "Date validation is now strict; empty values are invalid."),
            (r'IsEmpty\(\)', r'IsValid\(\)', "Validation logic improved; empty values are now properly validated."),
            (r'==\s*null', r'!=\s*null', "Null checking improved; null values are now properly handled."),
        ]
        
        self.filtering_patterns = [
            (r'FilterOutSharedRemovedByUser', "Filtering rules changed; users now see fewer shared items."),
            (r'inUse\s*=\s*true', "Backend now supports filtering by active/inactive state."),
            (r'FilterSharedList', "Shared list filtering logic updated."),
        ]
        
        self.persistence_patterns = [
            (r'\.Save\(\)', "Data persistence added; changes are now saved."),
            (r'\.Store\(\)', "Data storage logic updated."),
            (r'\.Persist\(\)', "Data persistence mechanism improved."),
        ]
    
    def classify_change(self, change, context: Dict) -> Optional[BehaviorModel]:
        """
        Classify a code change into a behavior model.
        
        Args:
            change: CodeChange object
            context: Additional context (diff, files, etc.)
            
        Returns:
            BehaviorModel or None
        """
        diff = context.get('diff', '')
        diff_lower = diff.lower()
        
        # Determine behavior type
        behavior_type = self._determine_behavior_type(change, diff)
        
        if behavior_type is None:
            return None
        
        # Generate before/after descriptions
        before_desc, after_desc = self.generate_behavior_description(
            change, context, behavior_type
        )
        
        # Identify impact areas
        impact_areas = self._identify_impact_areas(change, diff, context)
        
        # Get affected functions
        affected_functions = [change.element_name] if change.element_name else []
        
        return BehaviorModel(
            behavior_type=behavior_type,
            before_description=before_desc,
            after_description=after_desc,
            impact_areas=impact_areas,
            affected_functions=affected_functions,
            severity=self._assess_severity(change, behavior_type)
        )
    
    def _determine_behavior_type(self, change, diff: str) -> Optional[BehaviorType]:
        """Determine the type of behavior change."""
        diff_lower = diff.lower()
        element_type = change.element_type.lower()
        change_type = change.change_type.lower()
        
        # Validation changes
        if (re.search(r'isempty|hasdate|isvalid|validate', diff_lower) or
            (element_type == 'condition' and 'empty' in diff_lower)):
            return BehaviorType.VALIDATION
        
        # Filtering changes
        if (re.search(r'filter|inuse|removed|shared', diff_lower) or
            'filter' in change.element_name.lower()):
            return BehaviorType.FILTERING
        
        # Persistence changes
        if (re.search(r'\.save\(\)|\.store\(\)|\.persist\(\)|\.update\(\)', diff_lower) or
            change_type == 'added' and 'save' in diff_lower):
            return BehaviorType.PERSISTENCE
        
        # UI-visible changes
        if (element_type == 'condition' and change_type == 'modified' or
            re.search(r'display|show|render|column|list', diff_lower)):
            return BehaviorType.UI_VISIBLE
        
        # Logic changes
        if element_type in ['condition', 'return']:
            return BehaviorType.LOGIC
        
        return None
    
    def generate_behavior_description(self, change, context: Dict, behavior_type: BehaviorType) -> Tuple[str, str]:
        """
        Generate before/after behavior descriptions.
        
        Args:
            change: CodeChange object
            context: Additional context
            behavior_type: Type of behavior change
            
        Returns:
            Tuple of (before_description, after_description)
        """
        diff = context.get('diff', '')
        change_type = change.change_type.lower()
        
        if behavior_type == BehaviorType.VALIDATION:
            return self._generate_validation_description(change, diff)
        elif behavior_type == BehaviorType.FILTERING:
            return self._generate_filtering_description(change, diff)
        elif behavior_type == BehaviorType.PERSISTENCE:
            return self._generate_persistence_description(change, diff)
        elif behavior_type == BehaviorType.UI_VISIBLE:
            return self._generate_ui_description(change, diff)
        elif behavior_type == BehaviorType.LOGIC:
            return self._generate_logic_description(change, diff)
        else:
            return self._generate_generic_description(change, diff)
    
    def _generate_validation_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate validation change descriptions."""
        # Check for IsEmpty -> HasDate replacement
        if re.search(r'-\s*.*\.IsEmpty\(\)|-\s*.*IsEmpty\(', diff) and \
           re.search(r'\+\s*.*\.HasDate\(\)|\+\s*.*HasDate\(', diff):
            return (
                "Empty date/time values were treated as valid, causing incorrect validation.",
                "System now requires a valid date (HasDate()), ensuring proper date validation."
            )
        
        # Check for validation method additions
        if re.search(r'\+\s*.*\.IsValid\(\)|\+\s*.*IsValid\(', diff):
            return (
                "Validation logic may have been insufficient.",
                "Added IsValid() validation to improve data integrity checks."
            )
        
        return (
            "Previous validation logic may have had issues.",
            "Validation logic has been improved to ensure data integrity."
        )
    
    def _generate_filtering_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate filtering change descriptions."""
        if 'FilterOutSharedRemovedByUser' in diff:
            return (
                "Items removed by the user still appeared in shared lists.",
                "FilterOutSharedRemovedByUser() now excludes removed items (InUse = 0) from shared lists."
            )
        
        if re.search(r'\+\s*.*\([^)]*inUse|inUse\s*[,)]', diff, re.IGNORECASE):
            return (
                "Functions did not support filtering by usage status.",
                "Functions now accept 'inUse' parameter to filter items by their active/inactive state."
            )
        
        return (
            "Filtering logic may have been incomplete.",
            "Filtering logic has been updated to improve item selection."
        )
    
    def _generate_persistence_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate persistence change descriptions."""
        if re.search(r'\+\s*.*\.Save\(\)', diff, re.IGNORECASE):
            return (
                "Data was not being saved correctly.",
                "Data is now properly saved when Save() is called."
            )
        
        if re.search(r'\+\s*.*\.Store\(\)', diff, re.IGNORECASE):
            return (
                "Data storage may have had issues.",
                "Data storage logic has been improved to ensure persistence."
            )
        
        return (
            "Data persistence may have been unreliable.",
            "Data persistence has been fixed to ensure data is saved correctly."
        )
    
    def _generate_ui_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate UI-visible change descriptions."""
        if 'collectiontime' in diff.lower() or 'collection time' in diff.lower():
            return (
                "Collection time column may have displayed incorrect values or 'Invalid value' inappropriately.",
                "Collection time column now displays correct values with proper validation."
            )
        
        if 'column' in diff.lower() and 'display' in diff.lower():
            return (
                "Column display logic may have had issues.",
                "Column display logic has been updated to show correct values."
            )
        
        return (
            "UI display logic may have been incorrect.",
            "UI display logic has been updated to improve user experience."
        )
    
    def _generate_logic_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate logic change descriptions."""
        if change.element_type == 'condition' and change.change_type == 'modified':
            return (
                "Previous conditional logic may have handled cases differently.",
                "Conditional logic has been updated, potentially changing control flow and behavior."
            )
        
        if change.element_type == 'return':
            return (
                "Return value handling may have been inconsistent.",
                "Return value handling has been improved for better predictability."
            )
        
        return (
            "Logic may have had issues.",
            "Logic has been updated to improve functionality."
        )
    
    def _generate_generic_description(self, change, diff: str) -> Tuple[str, str]:
        """Generate generic behavior descriptions."""
        change_type = change.change_type.lower()
        
        if change_type == 'added':
            return (
                "Previous implementation did not include this functionality.",
                f"New functionality added: {change.element_name}"
            )
        elif change_type == 'removed':
            return (
                f"Functionality {change.element_name} was available.",
                "This functionality has been removed or refactored."
            )
        else:
            return (
                "Previous behavior.",
                "Behavior has been updated to improve functionality."
            )
    
    def _identify_impact_areas(self, change, diff: str, context: Dict) -> List[str]:
        """Identify areas impacted by the change."""
        impact_areas = []
        diff_lower = diff.lower()
        
        # Check for common impact patterns
        if 'collection' in diff_lower or 'collectiontime' in diff_lower:
            impact_areas.append("Order list view")
            impact_areas.append("Order details")
            impact_areas.append("Collection workflow")
        
        if 'dashboard' in diff_lower:
            impact_areas.append("Dashboard management")
            impact_areas.append("Shared dashboard lists")
        
        if 'sample' in diff_lower and 'description' in diff_lower:
            impact_areas.append("Sample collection")
            impact_areas.append("Order creation")
        
        if 'filter' in diff_lower:
            impact_areas.append("List filtering")
            impact_areas.append("User interface")
        
        if not impact_areas:
            impact_areas.append("Affected functionality")
        
        return impact_areas
    
    def _assess_severity(self, change, behavior_type: BehaviorType) -> str:
        """Assess the severity of a change."""
        # High severity for validation and persistence changes
        if behavior_type in [BehaviorType.VALIDATION, BehaviorType.PERSISTENCE]:
            return "high"
        
        # Medium severity for filtering and UI changes
        if behavior_type in [BehaviorType.FILTERING, BehaviorType.UI_VISIBLE]:
            return "medium"
        
        # Low severity for logic changes
        return "low"
    
    def map_pattern_to_behavior(self, pattern: str, diff_context: str) -> str:
        """
        Map a detected pattern to a behavior description.
        
        Args:
            pattern: Detected code pattern
            diff_context: Diff context
            
        Returns:
            Behavior description string
        """
        # Check validation patterns
        for before_pattern, after_pattern, description in self.validation_patterns:
            if re.search(before_pattern, diff_context) and re.search(after_pattern, diff_context):
                return description
        
        # Check filtering patterns
        for pattern, description in self.filtering_patterns:
            if re.search(pattern, diff_context, re.IGNORECASE):
                return description
        
        # Check persistence patterns
        for pattern, description in self.persistence_patterns:
            if re.search(pattern, diff_context, re.IGNORECASE):
                return description
        
        return "Code behavior has been updated."
    
    def detect_ui_impact(self, changes: List, diff: str) -> List[UIChange]:
        """
        Detect UI-visible changes.
        
        Args:
            changes: List of CodeChange objects
            diff: Unified diff string
            
        Returns:
            List of UIChange objects
        """
        ui_changes = []
        diff_lower = diff.lower()
        
        # Detect display logic changes
        if 'collectiontime' in diff_lower or 'collection time' in diff_lower:
            ui_changes.append(UIChange(
                change_type="column",
                component="Orders List",
                before_behavior="Collection time column displayed 'Invalid value' for some orders",
                after_behavior="Collection time column now displays actual time values correctly",
                affected_screens=["Orders List", "Order Details"]
            ))
        
        # Detect filter changes
        if re.search(r'filteroutsharedremoved|filter.*removed', diff_lower):
            ui_changes.append(UIChange(
                change_type="filter",
                component="Shared Lists",
                before_behavior="Removed items still appeared in shared lists",
                after_behavior="Removed items are now filtered out from shared lists",
                affected_screens=["Dashboard Lists", "Shared Item Selectors"]
            ))
        
        # Detect error message changes
        if re.search(r'-\s*.*invalid|\+\s*.*hasdate', diff, re.IGNORECASE):
            ui_changes.append(UIChange(
                change_type="error_message",
                component="Validation Messages",
                before_behavior="Showed 'Invalid value' incorrectly",
                after_behavior="Shows appropriate validation messages based on actual data state",
                affected_screens=["All forms with date fields"]
            ))
        
        return ui_changes
    
    def calculate_impact_score(self, change, context: Dict) -> ImpactScore:
        """
        Calculate impact score for a change.
        
        Args:
            change: CodeChange object
            context: Additional context
            
        Returns:
            ImpactScore object
        """
        behavior_type = self._determine_behavior_type(change, context.get('diff', ''))
        severity = self._assess_severity(change, behavior_type) if behavior_type else "medium"
        
        # Determine affected users
        diff = context.get('diff', '').lower()
        if 'shared' in diff or 'user' in diff:
            affected_users = "many"
        elif 'dashboard' in diff or 'list' in diff:
            affected_users = "many"
        else:
            affected_users = "few"
        
        # Determine risk level
        if severity == "high":
            risk_level = "high"
        elif severity == "medium":
            risk_level = "medium"
        else:
            risk_level = "low"
        
        # Get affected areas
        affected_areas = self._identify_impact_areas(change, context.get('diff', ''), context)
        
        return ImpactScore(
            severity=severity,
            affected_users=affected_users,
            risk_level=risk_level,
            affected_areas=affected_areas
        )

