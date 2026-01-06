#!/usr/bin/env python3
"""Verification script to check if the development environment is properly set up."""

import os
import sys
from pathlib import Path


def check_file_exists(path: str, description: str) -> bool:
    """Check if a file exists and print status."""
    file_path = Path(path)
    exists = file_path.exists()
    status = "✅" if exists else "❌"
    print(f"{status} {description}: {path}")
    return exists


def check_env_var(var_name: str) -> bool:
    """Check if an environment variable is set."""
    exists = var_name in os.environ
    status = "✅" if exists else "❌"
    value = os.environ.get(var_name, "NOT SET")
    # Hide sensitive values
    if "KEY" in var_name or "SECRET" in var_name:
        value = "***" if exists else "NOT SET"
    print(f"{status} Environment variable: {var_name} = {value}")
    return exists


def main():
    """Run all verification checks."""
    print("=" * 60)
    print("Multi-Agent Orchestrator - Setup Verification")
    print("=" * 60)
    print()

    all_passed = True

    # Check project structure
    print("📁 Project Structure:")
    print("-" * 40)

    required_files = [
        ("src/main.py", "Main FastAPI application"),
        ("src/core/state.py", "State management"),
        ("src/agents/base.py", "Base agent"),
        ("src/agents/pm.py", "PM agent"),
        ("src/agents/manager.py", "Manager agent"),
        ("src/agents/engineer.py", "Engineer agent"),
        ("src/agents/tester.py", "Tester agent"),
        ("src/orchestrator/orchestrator.py", "Orchestrator"),
        ("src/llm/client.py", "LLM client"),
        ("static/index.html", "Frontend HTML"),
        ("static/app.js", "Frontend JavaScript"),
        ("static/styles.css", "Frontend CSS"),
        (".env", "Environment variables"),
    ]

    for file_path, description in required_files:
        if not check_file_exists(file_path, description):
            all_passed = False

    print()

    # Check environment variables
    print("🔐 Environment Variables:")
    print("-" * 40)

    env_vars = [
        "DEEPSEEK_API_KEY",
    ]

    for var_name in env_vars:
        if not check_env_var(var_name):
            all_passed = False

    print()

    # Check if uv is installed
    print("📦 Dependencies:")
    print("-" * 40)

    import subprocess

    try:
        result = subprocess.run(["uv", "--version"], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print(f"✅ uv installed: {result.stdout.strip()}")
        else:
            print("❌ uv not installed")
            all_passed = False
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        print(f"❌ uv not installed or not accessible: {e}")
        all_passed = False

    print()

    # Summary
    print("=" * 60)
    if all_passed:
        print("✅ All checks passed! You're ready to use the CLI.")
        print()
        print("Next steps:")
        print("1. Run interactive mode: python main.py")
        print("2. Or run single request: python main.py 'Build a task manager API'")
    else:
        print("❌ Some checks failed. Please fix the issues above.")
        print()
        print("Common fixes:")
        print("- Missing .env file? Copy .env.example to .env and add your API key")
        print("- Missing dependencies? Run: uv sync")
        print("- uv not installed? Visit: https://github.com/astral-sh/uv")
        sys.exit(1)

    print("=" * 60)


if __name__ == "__main__":
    main()
