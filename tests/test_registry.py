"""Tests for agent registry."""

import pytest

from src.agents.registry import (
    get_agent_metadata,
    get_all_agent_roles,
    get_agent_capabilities,
    can_agent_perform_action,
    get_agents_for_phase,
    get_valid_handoff_targets,
    validate_handoff,
    AgentCapability,
    AgentMetadata,
)


class TestAgentMetadata:
    """Test agent metadata retrieval."""

    def test_get_agent_metadata_pm(self):
        """Test getting PM metadata."""
        metadata = get_agent_metadata("pm")
        assert metadata.role == "pm"
        assert metadata.name == "Product Manager"
        assert metadata.color == "#3B82F6"
        assert metadata.can_initiate is True
        assert metadata.can_receive_from_user is True
        assert len(metadata.capabilities) == 3

    def test_get_agent_metadata_manager(self):
        """Test getting Manager metadata."""
        metadata = get_agent_metadata("manager")
        assert metadata.role == "manager"
        assert metadata.name == "Technical Manager"
        assert metadata.color == "#10B981"
        assert metadata.can_initiate is False
        assert metadata.can_receive_from_user is False

    def test_get_agent_metadata_engineer(self):
        """Test getting Engineer metadata."""
        metadata = get_agent_metadata("engineer")
        assert metadata.role == "engineer"
        assert metadata.name == "Software Engineer"
        assert metadata.color == "#F59E0B"
        assert metadata.can_initiate is False

    def test_get_agent_metadata_tester(self):
        """Test getting Tester metadata."""
        metadata = get_agent_metadata("tester")
        assert metadata.role == "tester"
        assert metadata.name == "QA Tester"
        assert metadata.color == "#8B5CF6"
        assert metadata.can_initiate is False

    def test_get_agent_metadata_invalid_role(self):
        """Test getting metadata for invalid role raises error."""
        with pytest.raises(KeyError, match="Unknown agent role"):
            get_agent_metadata("invalid")


class TestAgentCapabilities:
    """Test agent capability queries."""

    def test_get_agent_capabilities_pm(self):
        """Test getting PM capabilities."""
        capabilities = get_agent_capabilities("pm")
        assert len(capabilities) == 3
        actions = [c.action for c in capabilities]
        assert "clarify" in actions
        assert "produce_prd" in actions
        assert "handoff" in actions

    def test_get_agent_capabilities_manager(self):
        """Test getting Manager capabilities."""
        capabilities = get_agent_capabilities("manager")
        actions = [c.action for c in capabilities]
        assert "review" in actions
        assert "approve" in actions
        assert "handoff" in actions
        assert "complete" in actions

    def test_can_agent_perform_action_true(self):
        """Test action check returns True for valid actions."""
        assert can_agent_perform_action("pm", "clarify") is True
        assert can_agent_perform_action("pm", "produce_prd") is True
        assert can_agent_perform_action("manager", "review") is True
        assert can_agent_perform_action("engineer", "write_code") is True
        assert can_agent_perform_action("tester", "write_tests") is True

    def test_can_agent_perform_action_false(self):
        """Test action check returns False for invalid actions."""
        assert can_agent_perform_action("pm", "write_code") is False
        assert can_agent_perform_action("tester", "produce_prd") is False
        assert can_agent_perform_action("engineer", "complete") is False


class TestAgentPhases:
    """Test agent-phase associations."""

    def test_get_agents_for_phase_requirements(self):
        """Test getting agents for requirements phase."""
        agents = get_agents_for_phase("requirements")
        assert "pm" in agents

    def test_get_agents_for_phase_architecture(self):
        """Test getting agents for architecture phase."""
        agents = get_agents_for_phase("architecture")
        assert "engineer" in agents
        assert "manager" in agents

    def test_get_agents_for_phase_implementation(self):
        """Test getting agents for implementation phase."""
        agents = get_agents_for_phase("implementation")
        assert "engineer" in agents
        assert "manager" in agents

    def test_get_agents_for_phase_testing(self):
        """Test getting agents for testing phase."""
        agents = get_agents_for_phase("testing")
        assert "tester" in agents
        assert "manager" in agents
        assert "engineer" in agents


class TestHandoffValidation:
    """Test handoff validation."""

    def test_get_valid_handoff_targets_from_pm(self):
        """Test valid handoff targets from PM."""
        targets = get_valid_handoff_targets("pm")
        assert targets == ["manager"]

    def test_get_valid_handoff_targets_from_manager(self):
        """Test valid handoff targets from Manager."""
        targets = get_valid_handoff_targets("manager")
        assert set(targets) == {"engineer", "tester", "pm"}

    def test_get_valid_handoff_targets_from_engineer(self):
        """Test valid handoff targets from Engineer."""
        targets = get_valid_handoff_targets("engineer")
        assert set(targets) == {"manager", "tester"}

    def test_get_valid_handoff_targets_from_tester(self):
        """Test valid handoff targets from Tester."""
        targets = get_valid_handoff_targets("tester")
        assert set(targets) == {"manager", "engineer"}

    def test_validate_handoff_valid(self):
        """Test valid handoffs return True."""
        assert validate_handoff("pm", "manager") is True
        assert validate_handoff("manager", "engineer") is True
        assert validate_handoff("engineer", "manager") is True
        assert validate_handoff("tester", "engineer") is True

    def test_validate_handoff_invalid(self):
        """Test invalid handoffs return False."""
        assert validate_handoff("pm", "tester") is False
        assert validate_handoff("pm", "engineer") is False
        assert validate_handoff("tester", "pm") is False


class TestRegistryExports:
    """Test registry module exports."""

    def test_get_all_agent_roles(self):
        """Test getting all agent roles."""
        roles = get_all_agent_roles()
        assert set(roles) == {"pm", "manager", "engineer", "tester"}

    def test_agent_metadata_completeness(self):
        """Test all agents have complete metadata."""
        for role in get_all_agent_roles():
            metadata = get_agent_metadata(role)
            assert isinstance(metadata, AgentMetadata)
            assert metadata.role == role
            assert metadata.name  # Not empty
            assert metadata.color  # Not empty
            assert metadata.description  # Not empty
            assert len(metadata.capabilities) > 0

    def test_capability_structure(self):
        """Test capability data structure."""
        pm_capabilities = get_agent_capabilities("pm")
        for capability in pm_capabilities:
            assert isinstance(capability, AgentCapability)
            assert capability.action  # Not empty
            assert capability.description  # Not empty
            assert isinstance(capability.produces_artifacts, bool)
            assert capability.required_phase  # Not empty
