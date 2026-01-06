"""Simple CLI interface for Multi-Agent Orchestrator."""

import asyncio
import logging
from pathlib import Path

from src.core.exceptions import StateError, RoutingError, LLMError
from src.orchestrator.orchestrator import Orchestrator
from src.output.writer import FileWriter

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Agent display names
AGENT_NAMES = {
    "pm": "🔵 Product Manager",
    "manager": "🟢 Technical Manager",
    "engineer": "🟠 Software Engineer",
    "tester": "🟣 QA Tester",
}

# Action display names
ACTION_NAMES = {
    "produce_prd": "📝 Producing PRD",
    "ask_question": "❓ Asking Question",
    "clarify": "🔍 Clarifying Requirements",
    "handoff": "🤝 Handing Off",
    "design_architecture": "🏗️ Designing Architecture",
    "write_code": "💻 Writing Code",
    "review_code": "👀 Reviewing Code",
    "write_tests": "🧪 Writing Tests",
    "report_issues": "🐛 Reporting Issues",
    "approve": "✅ Approving",
    "request_fixes": "🔧 Requesting Fixes",
    "complete": "🎉 Complete",
    "message": "💬 Message",
}


def print_separator(char="=", length=80):
    """Print a separator line."""
    print(char * length)


def print_agent_header(agent_name: str, action_name: str):
    """Print agent header with action."""
    print_separator()
    print(
        f"{AGENT_NAMES.get(agent_name, agent_name)} - {ACTION_NAMES.get(action_name, action_name)}"
    )
    print_separator()


def print_agent_content(content: str):
    """Print agent content with proper formatting."""
    print(content)
    print()


def print_file_updates(file_updates: dict):
    """Print file updates summary."""
    if not file_updates:
        return

    print_separator()
    print("📁 Files Created/Updated:")
    print_separator()

    for filename, content in file_updates.items():
        icon = (
            "🐍"
            if filename.endswith(".py")
            else "📝"
            if filename.endswith(".md")
            else "🧪"
            if filename.startswith("tests/")
            else "📄"
        )

        lines = len(content.split("\n"))
        size = f"{len(content)} chars"

        print(f"  {icon} {filename} ({lines} lines, {size})")

    print()


def print_next_steps(next_steps: list):
    """Print next steps if available."""
    if not next_steps:
        return

    print_separator()
    print("📋 Next Steps:")
    print_separator()

    for step in next_steps:
        print(f"  • {step}")

    print()


def print_questions(questions: list):
    """Print questions if available."""
    if not questions:
        return

    print_separator()
    print("❓ Questions:")
    print_separator()

    for question in questions:
        print(f"  • {question}")

    print()


def print_session_summary(session_id: str, files: dict):
    """Print session summary."""
    print_separator()
    print("🎉 Session Complete!")
    print_separator()
    print(f"Session ID: {session_id}")
    print(f"Total Files Generated: {len(files)}")

    if files:
        code_files = [f for f in files.keys() if f.endswith(".py")]
        test_files = [f for f in files.keys() if f.startswith("tests/")]
        doc_files = [f for f in files.keys() if f.endswith(".md")]

        print(f"  - Code Files: {len(code_files)}")
        print(f"  - Test Files: {len(test_files)}")
        print(f"  - Documentation: {len(doc_files)}")

    print_separator()
    print("Generated Files:")
    for filename in sorted(files.keys()):
        icon = (
            "🐍"
            if filename.endswith(".py")
            else "📝"
            if filename.endswith(".md")
            else "🧪"
            if filename.startswith("tests/")
            else "📄"
        )
        print(f"  {icon} {filename}")

    print_separator()


async def interactive_session():
    """Run an interactive session with the multi-agent system."""
    print_separator()
    print("🤖 Multi-Agent Orchestrator - CLI Interface")
    print_separator()
    print("Welcome! Describe what you want to build, and the AI team will help you.")
    print("Type 'quit' or 'exit' to end the session.")
    print_separator()

    # Initialize components
    print("\n⏳ Initializing Orchestrator...")
    orchestrator = Orchestrator()
    file_writer = FileWriter()
    print("✅ Ready!\n")

    session_id = None

    try:
        while True:
            # Get user input
            try:
                user_input = input("\n👤 You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n\n👋 Goodbye!")
                break

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit", "q"]:
                print("\n👋 Goodbye!")
                break

            # Start new session or continue existing one
            if not session_id:
                print("\n⏳ Starting new session...")
                try:
                    session_id = await orchestrator.start_session(user_input)
                    print(f"✅ Session started: {session_id}\n")
                except Exception as e:
                    logger.error(f"Failed to start session: {e}")
                    print(f"❌ Error starting session: {e}\n")
                    continue
            else:
                # Continue existing session
                print()

            # Process message
            try:
                action = await orchestrator.process_message(session_id, user_input, "user")

                # Get agent from state's conversation history
                state = await orchestrator.get_state(session_id)
                agent_name = "unknown"
                if state.conversation and len(state.conversation) > 0:
                    last_msg = state.conversation[-1]
                    if last_msg.role == "assistant":
                        agent_name = last_msg.agent
            except StateError as e:
                logger.error(f"State error: {e}")
                print(f"❌ Error: {e}\n")
                continue
            except RoutingError as e:
                logger.error(f"Routing error: {e}")
                print(f"❌ Error: {e}\n")
                continue
            except LLMError as e:
                logger.error(f"LLM error: {e}")
                print(f"❌ Error: {e}\n")
                continue
            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
                print(f"❌ Error: {e}\n")
                continue

            action_name = getattr(action, "action", "message")
            content = getattr(action, "content", "")
            thought = getattr(action, "thought", "")
            file_updates = getattr(action, "file_updates", {})
            next_steps = getattr(action, "next_steps", [])
            questions = getattr(action, "questions", [])
            target_agent = getattr(action, "target_agent", None)

            # Display response
            print_agent_header(agent_name, action_name)

            if thought:
                print(f"💭 Thought: {thought}\n")

            print_agent_content(content)

            if file_updates:
                print_file_updates(file_updates)

            if next_steps:
                print_next_steps(next_steps)

            if questions:
                print_questions(questions)

            # Auto-continue if not complete and target is not user
            if action_name != "complete" and target_agent and target_agent != "user":
                print(f"⏳ Continuing to {AGENT_NAMES.get(target_agent, target_agent)}...")

                try:
                    next_action = await orchestrator.continue_conversation(session_id)
                    while next_action and next_action.action != "complete":
                        # Get agent info
                        next_agent = getattr(next_action, "agent", "unknown")
                        next_action_name = getattr(next_action, "action", "message")
                        next_content = getattr(next_action, "content", "")
                        next_thought = getattr(next_action, "thought", "")
                        next_file_updates = getattr(next_action, "file_updates", {})
                        next_next_steps = getattr(next_action, "next_steps", [])
                        next_questions = getattr(next_action, "questions", [])
                        next_target_agent = getattr(next_action, "target_agent", None)

                        # Display response
                        print_agent_header(next_agent, next_action_name)

                        if next_thought:
                            print(f"💭 Thought: {next_thought}\n")

                        print_agent_content(next_content)

                        if next_file_updates:
                            print_file_updates(next_file_updates)

                        if next_next_steps:
                            print_next_steps(next_next_steps)

                        if next_questions:
                            print_questions(next_questions)

                        # Continue to next agent if not complete
                        if next_action_name == "complete":
                            break
                        elif next_target_agent and next_target_agent != "user":
                            print(
                                f"⏳ Continuing to {AGENT_NAMES.get(next_target_agent, next_target_agent)}..."
                            )
                            next_action = await orchestrator.continue_conversation(session_id)
                        else:
                            break

                except Exception as e:
                    logger.error(f"Error during auto-continue: {e}")
                    print(f"❌ Error: {e}\n")

            # Check if complete
            if action_name == "complete":
                try:
                    files = await file_writer.get_all_files(session_id)
                    print_session_summary(session_id, files)
                    session_id = None
                except Exception as e:
                    logger.error(f"Error getting files: {e}")

    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        print(f"\n❌ Unexpected error: {e}\n")


async def single_run(requirement: str):
    """Run a single requirement without interactive mode."""
    print_separator()
    print("🤖 Multi-Agent Orchestrator - Single Run Mode")
    print_separator()
    print(f"Requirement: {requirement}")
    print_separator()

    # Initialize components
    print("\n⏳ Initializing Orchestrator...")
    orchestrator = Orchestrator()
    file_writer = FileWriter()
    print("✅ Ready!\n")

    try:
        # Start session
        session_id = await orchestrator.start_session(requirement)
        print(f"✅ Session started: {session_id}\n")

        # Process initial message
        action = await orchestrator.process_message(session_id, requirement, "user")

        # Auto-continue until complete
        while action and action.action != "complete":
            # Get agent from state's conversation history
            state = await orchestrator.get_state(session_id)
            agent_name = "unknown"
            if state.conversation and len(state.conversation) > 0:
                last_msg = state.conversation[-1]
                if last_msg.role == "assistant":
                    agent_name = last_msg.agent

            # Display response
            action_name = getattr(action, "action", "message")
            content = getattr(action, "content", "")
            thought = getattr(action, "thought", "")
            file_updates = getattr(action, "file_updates", {})

            print_agent_header(agent_name, action_name)

            if thought:
                print(f"💭 Thought: {thought}\n")

            print_agent_content(content)

            if file_updates:
                print_file_updates(file_updates)

            # Continue to next agent
            action = await orchestrator.continue_conversation(session_id)

        # Show summary
        files = await file_writer.get_all_files(session_id)
        print_session_summary(session_id, files)

    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        print(f"\n❌ Error: {e}\n")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # Single run mode
        requirement = " ".join(sys.argv[1:])
        asyncio.run(single_run(requirement))
    else:
        # Interactive mode
        asyncio.run(interactive_session())
