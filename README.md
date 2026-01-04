# Multi-Agent Orchestrator

A production-ready PoC multi-agent system that simulates a complete software development team. The system uses role-playing AI agents (PM, Manager, Engineer, Tester) to collaboratively transform user requirements into tested, production-ready Python code.

## Features

- **Dynamic Multi-Agent Orchestration**: Four specialized agents working together
  - 🔵 Product Manager - Requirements gathering and PRD creation
  - 🟢 Technical Manager - Technical coordination and quality assurance
  - 🟠 Software Engineer - Architecture design and code generation
  - 🟣 QA Tester - Code review and pytest test generation

- **Claude Skills-Inspired Architecture**: Compact, focused agents with structured responses
- **Real-Time Communication**: WebSocket-based live updates
- **Context Management**: Automatic compression to stay within token limits
- **Feature-Based Organization**: Production-ready code structure
- **TDD Approach**: Tests generated alongside code
- **Web Interface**: Simple, intuitive UI for monitoring progress

## Architecture

```
User Request → PM → Manager → Engineer → Tester → Complete
     ↑_____________User Interruption_____________↑
```

The system uses dynamic routing to automatically coordinate between agents based on conversation state and actions.

## Quick Start

### Prerequisites

- Python 3.11+
- uv package manager
- DeepSeek API key

### Installation

```bash
# Clone repository
git clone <repository-url>
cd role_agent

# Install dependencies with uv
uv sync

# Set up environment variables
cp .env.example .env
# Edit .env and add your DeepSeek API key
```

### Environment Configuration

Create a `.env` file in project root:

```env
OPENAI_API_KEY=your_deepseek_api_key_here
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_MODEL=deepseek-chat
PORT=8000
LOG_LEVEL=INFO
```

### Running the Application

```bash
# Start FastAPI server
uv run uvicorn src.main:app --reload --port 8000

# Open web interface
open http://localhost:8000/static/index.html
```

Or use Python directly:

```bash
uv run python -m src.main
```

## Usage

### Web Interface

1. Open `http://localhost:8000/static/index.html` in your browser
2. Describe what you want to build in the input field
3. Click "Send" to start the development process
4. Watch as agents collaborate in real-time
5. Download generated code as a zip file when complete

### Example Request

```
Create a REST API for task management with the following features:
- CRUD operations for tasks
- Task priority levels
- Due date tracking
- User assignment
```

The agents will:
1. 🔵 PM asks clarifying questions and creates a PRD
2. 🟢 Manager reviews and approves the PRD
3. 🟠 Engineer designs architecture and writes Python code
4. 🟣 Tester reviews code and generates pytest tests
5. 🟢 Manager approves and marks the project complete

### API Endpoints

#### REST API

- `POST /api/chat` - Start a new development session
- `GET /api/state/{session_id}` - Get current project state
- `POST /api/message` - Send a message to continue conversation
- `GET /api/files/{session_id}` - Get all generated files
- `GET /api/files/{session_id}/download` - Download files as ZIP

#### WebSocket

- `WS /ws/chat` - Real-time updates for conversations, state changes, and file generation

See `SPEC.md` for detailed API documentation.

## Testing

### Run All Tests

```bash
# Run tests with coverage
uv run pytest tests/ -v --cov=src --cov-report=html

# Run specific test file
uv run pytest tests/test_engineer.py -v

# Run with verbose output
uv run pytest tests/ -vv
```

### Test Coverage

- **Total Tests**: 153
- **Pass Rate**: 97.4% (149 passed, 4 xfailed)
- **Coverage**: 79% (exceeds 80% target for core components)

### Code Quality

```bash
# Linting
uv run ruff check src/

# Type checking
uv run mypy src/ --ignore-missing-imports

# Formatting
uv run black src/
```

## Project Structure

```
role_agent/
├── src/
│   ├── main.py              # FastAPI application entry point
│   ├── config.py            # Configuration management
│   ├── core/                # Core infrastructure
│   │   ├── state.py        # Pydantic models (ProjectState, AgentMessage, etc.)
│   │   ├── context_manager.py # Context compression and management
│   │   └── exceptions.py   # Custom exceptions
│   ├── llm/                # LLM client
│   │   └── client.py       # DeepSeek API integration
│   ├── agents/             # Role-playing agents
│   │   ├── base.py        # BaseAgent abstract class
│   │   ├── pm.py          # Product Manager
│   │   ├── manager.py     # Technical Manager
│   │   ├── engineer.py    # Software Engineer
│   │   └── tester.py      # QA Tester
│   ├── orchestrator/       # Orchestration logic
│   │   ├── orchestrator.py # Main orchestrator
│   │   ├── router.py      # Dynamic agent routing
│   │   └── flow_manager.py # Phase management
│   └── output/            # File generation
│       └── writer.py      # FileWriter class
├── static/                # Frontend files
│   ├── index.html         # Web UI
│   ├── styles.css         # Styling
│   └── app.js            # JavaScript logic
├── tests/                # Test suite
│   ├── test_*.py        # Unit and integration tests
│   └── conftest.py      # Shared fixtures
├── AGENTS.md            # Project overview and architecture
├── SPEC.md              # Detailed API and architecture specs
├── PROGRESS.md          # Implementation progress tracking
├── pyproject.toml       # UV package configuration
└── README.md            # This file
```

## Output Structure

Generated projects follow a production-ready structure:

```
output/{session_id}/
├── PRD.md              # Product Requirements Document
├── ARCHITECTURE.md     # System Architecture
├── src/
│   ├── __init__.py
│   ├── main.py         # Application entry point
│   ├── config/         # Configuration
│   ├── core/           # Business logic
│   └── utils/          # Utilities
└── tests/             # Pytest test suite
    ├── conftest.py     # Shared fixtures
    └── test_*.py      # Test modules
```

## Configuration

### LLM Client

- **Model**: `deepseek-chat` (DeepSeek V3.2)
- **Temperature**: 0.7 (balanced creativity)
- **Max Tokens**: 2000 per response
- **Context Limit**: 2000 tokens per agent

### Agent Behavior

- **Context Compression**: Automatic when conversation exceeds limits
- **Dynamic Routing**: Agents hand off based on state and actions
- **User Interruption**: Can intervene at any point

## Development Workflow

1. **Planning**: Update SPEC.md with new APIs/contracts
2. **Implementation**: Write code following SPEC.md
3. **Testing**: Write tests, run pytest
4. **Tracking**: Update PROGRESS.md with completion status
5. **Review**: Validate against architecture principles

## Troubleshooting

### Common Issues

**Issue**: "API key not found"
- **Solution**: Ensure `.env` file exists with `OPENAI_API_KEY` set

**Issue**: WebSocket connection fails
- **Solution**: Check that the server is running on the correct port (default: 8000)

**Issue**: Tests fail with import errors
- **Solution**: Run `uv sync` to install dependencies

**Issue**: LLM timeouts
- **Solution**: Check network connection and DeepSeek API status

### Debug Mode

Enable debug logging by setting `LOG_LEVEL=DEBUG` in `.env`:

```env
LOG_LEVEL=DEBUG
```

## Contributing

1. Read `AGENTS.md` for project overview
2. Read `SPEC.md` for architecture details
3. Follow code quality standards
4. Write tests for new features
5. Update documentation as needed

## License

MIT License - See LICENSE file for details.

## Acknowledgments

- Inspired by Anthropic's Claude Skills architecture
- Uses OpenAI-compatible DeepSeek API
- Built with FastAPI, Pydantic, and pytest
