"""
Configuration management for MCP server.

Handles loading configuration from environment variables and config files.
"""

import os
from typing import Optional
from dotenv import load_dotenv


class Config:
    """Configuration class for MCP server settings."""
    
    def __init__(self):
        """Initialize configuration from environment variables."""
        # Load .env file if it exists
        load_dotenv()
        
        # Jira configuration
        self.jira_url: Optional[str] = os.getenv("JIRA_URL")
        self.jira_username: Optional[str] = os.getenv("JIRA_USERNAME")
        self.jira_api_token: Optional[str] = os.getenv("JIRA_API_TOKEN")
        
        # Perforce configuration (from existing environment)
        self.p4port: Optional[str] = os.getenv("P4PORT")
        self.p4user: Optional[str] = os.getenv("P4USER")
        self.p4client: Optional[str] = os.getenv("P4CLIENT")
        
        # Test generation configuration
        self.test_output_base: str = os.getenv(
            "TEST_OUTPUT_BASE",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "UnitTests", "VC++")
        )
        
        # Default test template path
        self.test_template_path: str = os.path.join(
            os.path.dirname(__file__),
            "templates",
            "gtest_template.cpp"
        )
    
    def validate_jira_config(self) -> tuple[bool, Optional[str]]:
        """
        Validate Jira configuration.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self.jira_url:
            return False, "JIRA_URL environment variable is not set"
        if not self.jira_username:
            return False, "JIRA_USERNAME environment variable is not set"
        if not self.jira_api_token:
            return False, "JIRA_API_TOKEN environment variable is not set"
        return True, None
    
    def validate_perforce_config(self) -> tuple[bool, Optional[str]]:
        """
        Validate Perforce configuration.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not self.p4port:
            return False, "P4PORT environment variable is not set"
        if not self.p4user:
            return False, "P4USER environment variable is not set"
        if not self.p4client:
            return False, "P4CLIENT environment variable is not set"
        return True, None


# Global configuration instance
config = Config()

