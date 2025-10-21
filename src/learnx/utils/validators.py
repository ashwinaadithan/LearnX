import re
from typing import Optional


def validate_username(username: str) -> tuple[bool, Optional[str]]:
    """
    Validate username format.
    
    Returns:
        (is_valid, error_message)
    """
    if len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if len(username) > 50:
        return False, "Username must be at most 50 characters"
    
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return False, "Username can only contain letters, numbers, underscores, and hyphens"
    
    return True, None


def validate_email(email: str) -> tuple[bool, Optional[str]]:
    """Validate email format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(pattern, email):
        return False, "Invalid email format"
    
    return True, None


def validate_password_strength(password: str) -> tuple[bool, Optional[str]]:
    """
    Validate password strength.
    
    Requirements:
    - At least 8 characters
    - Contains uppercase and lowercase
    - Contains numbers
    - Contains special characters
    """
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain uppercase letters"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain lowercase letters"
    
    if not re.search(r'[0-9]', password):
        return False, "Password must contain numbers"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain special characters"
    
    return True, None


def validate_topic(topic: str) -> tuple[bool, Optional[str]]:
    """Validate learning topic."""
    if not topic or len(topic.strip()) == 0:
        return False, "Topic cannot be empty"
    
    if len(topic) > 200:
        return False, "Topic must be at most 200 characters"
    
    return True, None


def validate_days(days: int) -> tuple[bool, Optional[str]]:
    """Validate learning plan days."""
    if days < 1:
        return False, "Days must be at least 1"
    
    if days > 365:
        return False, "Days cannot exceed 365"
    
    return True, None


def validate_minutes_per_day(minutes: int) -> tuple[bool, Optional[str]]:
    """Validate daily time commitment."""
    if minutes < 15:
        return False, "Minimum 15 minutes per day required"
    
    if minutes > 480:
        return False, "Maximum 480 minutes (8 hours) per day"
    
    return True, None