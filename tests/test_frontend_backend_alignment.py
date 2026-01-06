"""Test frontend-backend API schema alignment.

This test verifies that the backend API responses match what the frontend expects.
"""

import pytest

from src.core.state import AgentAction


class TestFrontendBackendAlignment:
    """Test that backend responses align with frontend expectations."""

    def test_agent_action_has_all_frontend_fields(self):
        """Verify AgentAction has all fields expected by frontend."""
        # Create a sample action with file_updates
        action = AgentAction(
            thought="Creating a new feature",
            action="write_code",
            target_agent="tester",
            content="I've created the main feature file",
            file_updates={
                "src/main.py": "def main():\n    print('Hello')\n",
                "tests/test_main.py": "def test_main():\n    assert True\n",
            },
            next_steps=["Run tests", "Deploy"],
            questions=["Does this look good?"],
        )

        # Verify all fields expected by frontend are present
        assert hasattr(action, "thought")
        assert hasattr(action, "action")
        assert hasattr(action, "target_agent")
        assert hasattr(action, "content")
        assert hasattr(action, "file_updates")
        assert hasattr(action, "next_steps")
        assert hasattr(action, "questions")

        # Verify values
        assert action.thought == "Creating a new feature"
        assert action.action == "write_code"
        assert action.target_agent == "tester"
        assert action.content == "I've created the main feature file"
        assert len(action.file_updates) == 2
        assert "src/main.py" in action.file_updates
        assert "tests/test_main.py" in action.file_updates
        assert action.file_updates["src/main.py"] == "def main():\n    print('Hello')\n"
        assert len(action.next_steps) == 2
        assert len(action.questions) == 1

    def test_agent_action_model_dump_includes_file_updates(self):
        """Verify model_dump includes file_updates for JSON serialization."""
        action = AgentAction(
            thought="Creating files",
            action="write_code",
            content="Files created",
            file_updates={
                "example.py": "# Example file\nprint('hello')\n",
            },
        )

        # Test model_dump with mode='json' for proper serialization
        data = action.model_dump(mode='json')

        # Verify file_updates is in the dumped data
        assert "file_updates" in data
        assert isinstance(data["file_updates"], dict)
        assert len(data["file_updates"]) == 1
        assert "example.py" in data["file_updates"]
        assert data["file_updates"]["example.py"] == "# Example file\nprint('hello')\n"

        # Verify all other fields are present
        assert "thought" in data
        assert "action" in data
        assert "content" in data
        assert "target_agent" in data
        assert "next_steps" in data
        assert "questions" in data

    def test_agent_action_with_empty_file_updates(self):
        """Verify AgentAction works with empty file_updates."""
        action = AgentAction(
            thought="Need clarification",
            action="clarify",
            content="I need clarification",
        )

        # Should have empty file_updates
        assert action.file_updates == {}

        # Should serialize correctly
        data = action.model_dump(mode='json')
        assert "file_updates" in data
        assert data["file_updates"] == {}

    def test_agent_action_all_action_types(self):
        """Verify all action types are valid."""
        valid_actions = [
            ("produce_prd", None),
            ("ask_question", None),
            ("handoff", "manager"),  # handoff requires target_agent
            ("complete", None),
            ("design_architecture", None),
            ("write_code", None),
            ("review_code", None),
            ("write_tests", None),
            ("report_issues", None),
            ("approve", None),
            ("request_fixes", None),
            ("clarify", None),
            ("review", None),
        ]

        for action_type, target_agent in valid_actions:
            action = AgentAction(
                thought=f"Performing {action_type}",
                action=action_type,
                content=f"Performing {action_type}",
                target_agent=target_agent,
            )
            assert action.action == action_type

            # Verify it serializes correctly
            data = action.model_dump(mode='json')
            assert data["action"] == action_type

    def test_agent_action_file_content_with_special_characters(self):
        """Verify file content with special characters is handled correctly."""
        special_content = """
def hello():
    # Comment with special chars: <>&"''
    s = "String with \\"quotes\\""
    return '{"json": "data"}'
"""

        action = AgentAction(
            thought="Creating file with special chars",
            action="write_code",
            content="File with special chars",
            file_updates={
                "special.py": special_content,
            },
        )

        # Should serialize correctly
        data = action.model_dump(mode='json')
        assert "file_updates" in data
        assert data["file_updates"]["special.py"] == special_content

    def test_agent_action_with_unicode(self):
        """Verify unicode content is handled correctly."""
        unicode_content = "# Unicode test\nprint('Hello 世界 🌍')\n"

        action = AgentAction(
            thought="Creating file with unicode",
            action="write_code",
            content="File with unicode",
            file_updates={
                "unicode.py": unicode_content,
            },
        )

        # Should serialize correctly
        data = action.model_dump(mode='json')
        assert data["file_updates"]["unicode.py"] == unicode_content
