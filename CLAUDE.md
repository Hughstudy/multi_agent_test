# Multi-Agent Orchestrator for Software Development

## Documentation Links

- **[README.md](doc/README.md)** - Project overview and introduction
- **[SPEC.md](doc/SPEC.md)** - Detailed architecture and API specifications
- **[PROGRESS.md](doc/PROGRESS.md)** - Implementation progress tracking
- **[API_VERIFICATION.md](doc/API_VERIFICATION.md)** - API verification documentation
- **[MEMORY_VERIFICATION.md](doc/MEMORY_VERIFICATION.md)** - Memory system verification
- **[FRONTEND_BACKEND_ALIGNMENT.md](doc/FRONTEND_BACKEND_ALIGNMENT.md)** - Frontend-backend alignment documentation
- **[FINAL_VERIFICATION.md](doc/FINAL_VERIFICATION.md)** - Final verification and testing results

## Project Overview

A production-ready PoC multi-agent system that simulates a complete software development team. The system uses role-playing agents (PM, Manager, Engineer, Tester) to collaboratively transform user requirements into tested, production-ready Python code.

## Purpose

This project demonstrates:
- Dynamic multi-agent orchestration using Claude Skills-inspired architecture
- Role-based agent collaboration with compact context management
- End-to-end software development workflow automation
- Production-ready code generation with quality assurance

## Architecture Principles

### 1. Agent Design (Claude Skills Pattern)
- Each agent is a focused, compact module
- Structured JSON responses for efficient communication
- Context-aware with automatic compression (≤2000 tokens)
- Role-specific prompts and behaviors

### 2. Orchestrator Pattern
- Dynamic routing based on conversation state
- Agent handoffs with state preservation
- Context window management with smart compression
- Support for extended conversations

### 3. Test-Driven Development (TDD)
- Write tests before implementation code
- Use pytest as the primary test framework
- Maintain high test coverage (>80%)
- Integration tests validate complete workflows

### 4. Documentation-First Development
- [SPEC.md](doc/SPEC.md) defines all APIs and module contracts
- [PROGRESS.md](doc/PROGRESS.md) tracks implementation status
- Update docs before/after code changes
- Architecture decisions must be documented

### 5. Code Quality Standards
- Type hints on all public functions
- Docstrings following Google style
- PEP 8 compliance
- Production-ready code structure
- Feature/module-based organization

### 6. Progressive Development
- Build incrementally in phases
- Test each phase before moving forward
- Fail fast and iterate
- Maintain working state at all times

### 7. API Usage Best Practices
- **Always use Context7 MCP** to verify correct API usage for new packages
- Query Context7 before using unfamiliar libraries or frameworks
- Check latest API documentation and examples
- Ensure compatibility and best practices
- This prevents common API misuse and keeps code up-to-date

## Agent Roles

### Product Manager (PM)
- **Primary**: Understand user requirements
- **Secondary**: Produce PRD, ask clarifications
- **Color**: 🔵 Blue

### Technical Manager
- **Primary**: Coordinate technical work, review outputs
- **Secondary**: Ensure quality standards, manage flow
- **Color**: 🟢 Green

### Software Engineer
- **Primary**: Design architecture, write Python code
- **Secondary**: Implement features, refactor based on feedback
- **Color**: 🟠 Orange

### QA Tester
- **Primary**: Code review, write pytest tests
- **Secondary**: Quality assurance, report issues
- **Color**: 🟣 Purple

## Technology Stack

- **Language**: Python 3.11+
- **Package Manager**: uv
- **LLM**: Qwen 3 (`qwen/qwen3-coder:free`)
- **Web Framework**: FastAPI
- **Frontend**: Vanilla JavaScript + HTML/CSS
- **Testing**: pytest, pytest-asyncio
- **Data Models**: Pydantic

## Development Workflow

1. **Planning**: Update [SPEC.md](doc/SPEC.md) with new APIs/contracts
2. **Implementation**: Write code following [SPEC.md](doc/SPEC.md)
3. **Testing**: Write tests, run pytest
4. **Tracking**: Update [PROGRESS.md](doc/PROGRESS.md) with completion status
5. **Review**: Validate against architecture principles

## Project Structure

```
role_agent/
├── AGENTS.md          # Soft link to CLAUDE.md - AI assistant instructions
├── CLAUDE.md          # AI assistant instructions (this file)
├── doc/               # Project documentation
│   ├── README.md      # Project overview
│   ├── SPEC.md        # Architecture and API specs
│   ├── PROGRESS.md    # Implementation progress
│   ├── API_VERIFICATION.md
│   ├── MEMORY_VERIFICATION.md
│   ├── FRONTEND_BACKEND_ALIGNMENT.md
│   └── FINAL_VERIFICATION.md
├── pyproject.toml     # UV package configuration
├── src/
│   ├── main.py        # FastAPI application entry
│   ├── config.py      # Configuration management
│   ├── core/          # State management, exceptions
│   ├── llm/           # DeepSeek LLM client
│   ├── agents/        # Agent implementations
│   ├── orchestrator/ # Orchestration logic
│   └── output/        # File writing utilities
├── static/            # Frontend files (HTML/CSS/JS)
└── tests/             # Test suite
```

## Quick Start

### Setup
```bash
# Install dependencies
uv sync

# Copy environment variables
cp .env.example .env
# Edit .env with your DeepSeek API key
```

### Run Development Server
```bash
# Backend
uv run uvicorn src.main:app --reload --port 8000

# Frontend (open in browser)
open static/index.html
```

### Run Tests
```bash
uv run pytest tests/ -v --cov=src
```

## Key Design Decisions

### Why Claude Skills Pattern?
- Modular, focused agents
- Easy to extend with new roles
- Clear separation of concerns
- Proven by Anthropic

### Why DeepSeek V3.2?
- OpenAI-compatible API
- Strong performance for reasoning
- Cost-effective for PoC
- Long context support

### Why Compact Context?
- Reduces API costs
- Faster response times
- Better focus on relevant information
- Enables longer conversations

### Why Dynamic Orchestrator?
- Adapts to conversation flow
- Supports user interruptions
- Natural agent handoffs
- More realistic team simulation

## Success Criteria

- ✅ 4 distinct agent roles with unique behaviors
- ✅ Dynamic conversation-based orchestration
- ✅ Compact context management (≤2000 tokens/agent)
- ✅ Generates PRD, architecture, Python code, pytest tests
- ✅ Production-ready project structure
- ✅ Feature/module-based file organization
- ✅ Simple web frontend with real-time updates
- ✅ Complete workflow from requirement to tested code
- ✅ Test coverage >80%
- ✅ Full documentation ([SPEC.md](doc/SPEC.md), [PROGRESS.md](doc/PROGRESS.md))

## Contributing

1. Read and understand [SPEC.md](doc/SPEC.md) before making changes
2. Update [PROGRESS.md](doc/PROGRESS.md) before starting implementation
3. Write tests for new features
4. Follow code quality standards
5. Update documentation as needed

## License

MIT License - See LICENSE file for details

## Contact

For questions or issues, please open a GitHub issue or contact the maintainers.
