"""
Jira client integration.

Handles communication with Jira REST API to post comments.
"""

import requests
from typing import Optional, Tuple
from requests.auth import HTTPBasicAuth
from config import config


class JiraClient:
    """Client for interacting with Jira."""
    
    def __init__(self):
        """Initialize Jira client."""
        self.base_url = config.jira_url.rstrip('/') if config.jira_url else None
        self.username = config.jira_username
        self.api_token = config.jira_api_token
    
    def _get_auth(self) -> Optional[HTTPBasicAuth]:
        """Get authentication object."""
        if not self.username or not self.api_token:
            return None
        return HTTPBasicAuth(self.username, self.api_token)
    
    def post_comment(self, issue_key: str, comment_text: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Post a comment to a Jira issue.
        
        Args:
            issue_key: Jira issue key (e.g., "PROJ-123")
            comment_text: The comment text to post
            
        Returns:
            Tuple of (success, comment_id, error_message)
        """
        if not self.base_url:
            return False, None, "Jira URL not configured"
        
        if not self.username or not self.api_token:
            return False, None, "Jira credentials not configured"
        
        url = f"{self.base_url}/rest/api/2/issue/{issue_key}/comment"
        
        payload = {
            "body": comment_text
        }
        
        try:
            response = requests.post(
                url,
                json=payload,
                auth=self._get_auth(),
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 201:
                comment_data = response.json()
                comment_id = comment_data.get("id")
                return True, comment_id, None
            elif response.status_code == 404:
                return False, None, f"Issue {issue_key} not found"
            elif response.status_code == 401:
                return False, None, "Authentication failed. Check Jira credentials"
            elif response.status_code == 403:
                return False, None, "Permission denied. Check user permissions for issue"
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                return False, None, error_msg
                
        except requests.exceptions.RequestException as e:
            return False, None, f"Request failed: {str(e)}"
    
    def get_issue(self, issue_key: str) -> Tuple[bool, Optional[dict], Optional[str]]:
        """
        Get details of a Jira issue.
        
        Args:
            issue_key: Jira issue key (e.g., "PROJ-123")
            
        Returns:
            Tuple of (success, issue_data, error_message)
        """
        if not self.base_url:
            return False, None, "Jira URL not configured"
        
        if not self.username or not self.api_token:
            return False, None, "Jira credentials not configured"
        
        url = f"{self.base_url}/rest/api/2/issue/{issue_key}"
        
        try:
            response = requests.get(
                url,
                auth=self._get_auth(),
                timeout=30
            )
            
            if response.status_code == 200:
                return True, response.json(), None
            elif response.status_code == 404:
                return False, None, f"Issue {issue_key} not found"
            elif response.status_code == 401:
                return False, None, "Authentication failed. Check Jira credentials"
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                return False, None, error_msg
                
        except requests.exceptions.RequestException as e:
            return False, None, f"Request failed: {str(e)}"

