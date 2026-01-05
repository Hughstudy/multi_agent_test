"""Tests for utility functions."""

from src.utils.helpers import (
    sanitize_filename,
    generate_session_id,
    truncate_text,
    safe_get,
    chunks,
    format_timestamp,
    validate_file_path,
    ensure_extension,
    merge_dicts,
    count_tokens,
    extract_code_blocks,
    is_valid_python_identifier,
    get_relative_path,
)
from datetime import datetime, timezone


class TestSanitizeFilename:
    """Test filename sanitization."""

    def test_removes_path_separators(self):
        assert sanitize_filename("test/file.py") == "test_file.py"
        assert sanitize_filename("test\\file.py") == "test_file.py"

    def test_removes_dangerous_chars(self):
        assert sanitize_filename("file<name>.py") == "filename.py"
        assert sanitize_filename('file"name".py') == "filename.py"

    def test_collapses_underscores(self):
        assert sanitize_filename("test___file.py") == "test_file.py"

    def test_trims_dots(self):
        assert sanitize_filename(".hidden") == "hidden"
        assert sanitize_filename("file.") == "file"

    def test_returns_default_for_empty(self):
        assert sanitize_filename("") == "file"
        assert sanitize_filename("...") == "file"


class TestGenerateSessionId:
    """Test session ID generation."""

    def test_generates_consistent_id(self):
        req = "Build a todo app"
        id1 = generate_session_id(req)
        id2 = generate_session_id(req)
        assert id1 == id2
        assert len(id1) == 8

    def test_generates_different_ids(self):
        id1 = generate_session_id("Build a todo app")
        id2 = generate_session_id("Build a calculator")
        assert id1 != id2


class TestTruncateText:
    """Test text truncation."""

    def test_truncates_long_text(self):
        result = truncate_text("Hello world", 8)
        assert result == "Hello..."
        assert len(result) == 8

    def test_keeps_short_text(self):
        assert truncate_text("Hi", 10) == "Hi"

    def test_custom_suffix(self):
        result = truncate_text("Hello world", 8, ">>")
        assert result == "Hello >>"
        assert len(result) == 8


class TestSafeGet:
    """Test safe dictionary access."""

    def test_gets_existing_key(self):
        assert safe_get({"a": 1}, "a", 0) == 1

    def test_returns_default_for_missing(self):
        assert safe_get({"a": 1}, "b", 0) == 0

    def test_returns_none_default(self):
        assert safe_get({"a": 1}, "b") is None


class TestChunks:
    """Test list chunking."""

    def test_chunks_list(self):
        assert chunks([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]

    def test_handles_empty_list(self):
        assert chunks([], 3) == []

    def test_handles_uneven_chunks(self):
        result = chunks([1, 2, 3, 4, 5], 3)
        assert result == [[1, 2, 3], [4, 5]]


class TestFormatTimestamp:
    """Test timestamp formatting."""

    def test_formats_current_time(self):
        result = format_timestamp()
        assert "UTC" in result
        # Format: YYYY-MM-DD HH:MM:SS UTC
        # Should be 20 characters but year varies
        assert len(result) >= 20

    def test_formats_provided_time(self):
        dt = datetime(2025, 1, 5, 12, 30, 45, tzinfo=timezone.utc)
        result = format_timestamp(dt)
        assert result == "2025-01-05 12:30:45 UTC"


class TestValidateFilePath:
    """Test file path validation."""

    def test_accepts_valid_paths(self):
        assert validate_file_path("src/main.py") is True
        assert validate_file_path("tests/test_app.py") is True
        assert validate_file_path("file.py") is True

    def test_rejects_path_traversal(self):
        assert validate_file_path("../etc/passwd") is False
        assert validate_file_path("src/../../etc/passwd") is False

    def test_rejects_absolute_paths(self):
        assert validate_file_path("/etc/passwd") is False
        assert validate_file_path("/usr/local/bin") is False

    def test_rejects_windows_paths(self):
        assert validate_file_path("C:\\Windows\\System32") is False
        assert validate_file_path("D:\\data\\file.txt") is False


class TestEnsureExtension:
    """Test extension enforcement."""

    def test_adds_extension(self):
        assert ensure_extension("test", ".py") == "test.py"
        assert ensure_extension("test", "py") == "test.py"

    def test_keeps_existing_extension(self):
        assert ensure_extension("test.py", ".py") == "test.py"
        assert ensure_extension("test.md", ".py") == "test.md.py"


class TestMergeDicts:
    """Test dictionary merging."""

    def test_merges_simple_dicts(self):
        result = merge_dicts({"a": 1}, {"b": 2})
        assert result == {"a": 1, "b": 2}

    def test_merges_nested_dicts(self):
        result = merge_dicts({"a": {"b": 1}}, {"a": {"c": 2}})
        assert result == {"a": {"b": 1, "c": 2}}

    def test_overwrites_non_dict_values(self):
        result = merge_dicts({"a": 1}, {"a": 2})
        assert result == {"a": 2}


class TestCountTokens:
    """Test token estimation."""

    def test_estimates_tokens(self):
        # Rough approximation: ~4 chars per token
        result = count_tokens("Hello world")
        assert result == 2  # "Hello world" = 11 chars // 4 = 2
        result = count_tokens("a" * 100)
        assert result == 25  # 100 chars // 4 = 25


class TestExtractCodeBlocks:
    """Test code block extraction."""

    def test_extracts_python_blocks(self):
        content = '```python\nprint("hi")\n```'
        assert extract_code_blocks(content) == ['print("hi")']

    def test_filters_by_language(self):
        content = '```python\nprint("hi")\n```\n```javascript\nconsole.log("hi")\n```'
        result = extract_code_blocks(content, "python")
        assert result == ['print("hi")']

    def test_extracts_unspecified_blocks(self):
        content = "```\ncode here\n```"
        assert extract_code_blocks(content) == ["code here"]


class TestIsValidPythonIdentifier:
    """Test Python identifier validation."""

    def test_accepts_valid_identifiers(self):
        assert is_valid_python_identifier("my_var") is True
        assert is_valid_python_identifier("_private") is True
        assert is_valid_python_identifier("CamelCase") is True
        assert is_valid_python_identifier("var123") is True

    def test_rejects_invalid_identifiers(self):
        assert is_valid_python_identifier("123var") is False
        assert is_valid_python_identifier("my-var") is False
        assert is_valid_python_identifier("my var") is False
        assert is_valid_python_identifier("") is False


class TestGetRelativePath:
    """Test relative path calculation."""

    def test_gets_relative_path(self):
        assert get_relative_path("src/core/state.py") == "core/state.py"
        assert get_relative_path("src/agents/base.py") == "agents/base.py"

    def test_handles_missing_base(self):
        assert get_relative_path("other/path/file.py") == "other/path/file.py"
