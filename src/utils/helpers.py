"""Utility functions for the application."""

import re
import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing/replacing dangerous characters.

    Args:
        filename: Original filename

    Returns:
        Sanitized filename safe for filesystem

    Examples:
        >>> sanitize_filename("test/file.py")
        'test_file.py'
        >>> sanitize_filename("file@name.py")
        'filename.py'
    """
    # Replace path separators and dangerous chars
    filename = filename.replace("/", "_").replace("\\", "_")
    filename = re.sub(r'[<>:"|?*]', "", filename)
    # Replace multiple underscores with single
    filename = re.sub(r"_+", "_", filename)
    # Remove leading/trailing underscores and dots
    filename = filename.strip("_.")
    # Ensure filename is not empty
    return filename or "file"


def generate_session_id(requirement: str) -> str:
    """
    Generate a deterministic session ID from requirement.

    Args:
        requirement: User requirement string

    Returns:
        Short hash-based session ID

    Examples:
        >>> generate_session_id("Build a todo app")
        'a3f5c2'
    """
    # Create hash of requirement
    hash_obj = hashlib.md5(requirement.encode())
    # Return first 8 characters of hex digest
    return hash_obj.hexdigest()[:8]


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """
    Truncate text to maximum length.

    Args:
        text: Text to truncate
        max_length: Maximum length (including suffix)
        suffix: Suffix to add if truncated

    Returns:
        Truncated text

    Examples:
        >>> truncate_text("Hello world", 8)
        'Hello...'
        >>> truncate_text("Hi", 10)
        'Hi'
    """
    if len(text) <= max_length:
        return text
    return text[: max_length - len(suffix)] + suffix


def safe_get(dictionary: Dict[str, Any], key: str, default: T = None) -> T:
    """
    Safely get value from dictionary with type safety.

    Args:
        dictionary: Dictionary to get value from
        key: Key to look up
        default: Default value if key not found

    Returns:
        Value from dictionary or default

    Examples:
        >>> safe_get({"a": 1}, "a", 0)
        1
        >>> safe_get({"a": 1}, "b", 0)
        0
    """
    return dictionary.get(key, default)


def chunks(lst: List[T], chunk_size: int) -> List[List[T]]:
    """
    Split list into chunks.

    Args:
        lst: List to split
        chunk_size: Size of each chunk

    Returns:
        List of chunks

    Examples:
        >>> chunks([1, 2, 3, 4, 5], 2)
        [[1, 2], [3, 4], [5]]
    """
    return [lst[i : i + chunk_size] for i in range(0, len(lst), chunk_size)]


def format_timestamp(dt: Optional[datetime] = None) -> str:
    """
    Format datetime for display.

    Args:
        dt: Datetime to format (uses current time if None)

    Returns:
        Formatted timestamp string

    Examples:
        >>> format_timestamp()
        '2025-01-05 12:34:56 UTC'
    """
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S UTC")


def validate_file_path(file_path: str) -> bool:
    """
    Validate file path is safe (no path traversal).

    Args:
        file_path: File path to validate

    Returns:
        True if path is safe, False otherwise

    Examples:
        >>> validate_file_path("src/main.py")
        True
        >>> validate_file_path("../etc/passwd")
        False
        >>> validate_file_path("/etc/passwd")
        False
    """
    # Check for path traversal
    if ".." in file_path:
        return False
    # Check for absolute paths
    if file_path.startswith("/"):
        return False
    # Check for Windows drive letters
    if re.match(r"^[A-Za-z]:", file_path):
        return False
    return True


def ensure_extension(filename: str, extension: str) -> str:
    """
    Ensure filename has the specified extension.

    Args:
        filename: Original filename
        extension: Extension to add (with or without dot)

    Returns:
        Filename with extension

    Examples:
        >>> ensure_extension("test", ".py")
        'test.py'
        >>> ensure_extension("test.py", ".py")
        'test.py'
    """
    # Ensure extension starts with dot
    if not extension.startswith("."):
        extension = "." + extension

    # Check if filename already has this extension
    if filename.endswith(extension):
        return filename

    return filename + extension


def merge_dicts(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deep merge two dictionaries.

    Args:
        base: Base dictionary
        updates: Updates to apply

    Returns:
        Merged dictionary

    Examples:
        >>> merge_dicts({"a": {"b": 1}}, {"a": {"c": 2}})
        {'a': {'b': 1, 'c': 2}}
    """
    result = base.copy()
    for key, value in updates.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts(result[key], value)
        else:
            result[key] = value
    return result


def count_tokens(text: str) -> int:
    """
    Estimate token count for text (rough approximation).

    Args:
        text: Text to count tokens for

    Returns:
        Estimated token count

    Note:
        This is a rough approximation. Actual token count depends
        on the tokenizer used by the LLM.

    Examples:
        >>> count_tokens("Hello world")
        3
    """
    # Rough approximation: ~4 characters per token
    return len(text) // 4


def extract_code_blocks(content: str, language: Optional[str] = None) -> List[str]:
    """
    Extract code blocks from markdown content.

    Args:
        content: Markdown content
        language: Optional language filter (e.g., "python")

    Returns:
        List of code blocks

    Examples:
        >>> extract_code_blocks("```python\\nprint('hi')\\n```")
        ["print('hi')"]
    """
    pattern = r"```(\w*)\n(.*?)```"
    blocks = []
    for match in re.finditer(pattern, content, re.DOTALL):
        block_language, code = match.groups()
        if language is None or block_language == language:
            blocks.append(code.strip())
    return blocks


def is_valid_python_identifier(name: str) -> bool:
    """
    Check if string is a valid Python identifier.

    Args:
        name: String to check

    Returns:
        True if valid Python identifier

    Examples:
        >>> is_valid_python_identifier("my_var")
        True
        >>> is_valid_python_identifier("123var")
        False
    """
    return bool(re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name))


def get_relative_path(file_path: str, base_path: str = "src") -> str:
    """
    Get relative path from base path.

    Args:
        file_path: Full file path
        base_path: Base directory

    Returns:
        Relative path

    Examples:
        >>> get_relative_path("src/core/state.py")
        'core/state.py'
    """
    parts = file_path.split("/")
    try:
        base_index = parts.index(base_path)
        return "/".join(parts[base_index + 1 :])
    except ValueError:
        return file_path
