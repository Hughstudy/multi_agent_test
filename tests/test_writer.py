"""File Writer tests."""

import os
import pytest
import tempfile
import shutil
from pathlib import Path

from src.output.writer import FileWriter


@pytest.fixture
def file_writer():
    """Create FileWriter instance with temp directory."""
    tmpdir = tempfile.mkdtemp()
    writer = FileWriter(output_dir=tmpdir)
    yield writer
    # Clean up after tests
    shutil.rmtree(tmpdir, ignore_errors=True)


def test_file_writer_initialization(file_writer):
    """Test FileWriter initialization."""
    assert file_writer.output_dir is not None


@pytest.mark.asyncio
async def test_write_prd(file_writer):
    """Test writing PRD file."""
    session_id = "test-session"
    prd_content = "# PRD\nBuild REST API"

    file_path = await file_writer.write_prd(session_id, prd_content)

    assert file_path is not None
    assert "PRD" in file_path
    assert session_id in file_path

    assert os.path.exists(file_path)
    with open(file_path, "r") as f:
        content = f.read()
        assert content == prd_content


@pytest.mark.asyncio
async def test_write_architecture(file_writer):
    """Test writing architecture file."""
    session_id = "test-session"
    arch_content = "# Architecture\nFastAPI with SQLAlchemy"

    file_path = await file_writer.write_architecture(session_id, arch_content)

    assert file_path is not None
    assert "architecture" in file_path or "ARCH" in file_path
    assert session_id in file_path

    assert os.path.exists(file_path)
    with open(file_path, "r") as f:
        content = f.read()
        assert content == arch_content


@pytest.mark.asyncio
async def test_write_code_single_file(file_writer):
    """Test writing single code file."""
    session_id = "test-session"
    code_files = {"main.py": "from fastapi import FastAPI\n\napp = FastAPI()"}

    file_paths = await file_writer.write_code(session_id, code_files)

    assert len(file_paths) == 1
    assert file_paths[0] is not None

    for path in file_paths:
        assert os.path.exists(path)

        with open(path, "r") as f:
            content = f.read()
            assert "FastAPI" in content


@pytest.mark.asyncio
async def test_write_code_multiple_files(file_writer):
    """Test writing multiple code files."""
    session_id = "test-session"
    code_files = {
        "main.py": "app code",
        "models/task.py": "Task model",
        "api/tasks.py": "Task endpoints",
    }

    file_paths = await file_writer.write_code(session_id, code_files)

    assert len(file_paths) == 3

    for path in file_paths:
        assert os.path.exists(path)


@pytest.mark.asyncio
async def test_write_code_nested_paths(file_writer):
    """Test writing code files with nested paths."""
    session_id = "test-session"
    code_files = {
        "models/task.py": "Task model",
        "services/task_service.py": "Task service",
        "api/v1/tasks.py": "Task API v1",
    }

    file_paths = await file_writer.write_code(session_id, code_files)

    assert len(file_paths) == 3

    assert any("models" in path for path in file_paths)
    assert any("services" in path for path in file_paths)
    assert any("api" in path for path in file_paths)


@pytest.mark.asyncio
async def test_write_tests_single_file(file_writer):
    """Test writing single test file."""
    session_id = "test-session"
    tests = {
        "test_main.py": "def test_app():\n    assert True",
    }

    file_paths = await file_writer.write_tests(session_id, tests)

    assert len(file_paths) == 1

    for path in file_paths:
        assert os.path.exists(path)
        assert "test_" in os.path.basename(path)


@pytest.mark.asyncio
async def test_write_tests_multiple_files(file_writer):
    """Test writing multiple test files."""
    session_id = "test-session"
    tests = {
        "test_main.py": "test main",
        "test_api.py": "test api",
        "conftest.py": "fixtures",
    }

    file_paths = await file_writer.write_tests(session_id, tests)

    assert len(file_paths) == 3

    for path in file_paths:
        assert os.path.exists(path)


@pytest.mark.asyncio
async def test_write_tests_nested_paths(file_writer):
    """Test writing test files with nested paths."""
    session_id = "test-session"
    tests = {
        "unit/test_models.py": "model tests",
        "integration/test_api.py": "api tests",
    }

    file_paths = await file_writer.write_tests(session_id, tests)

    assert len(file_paths) == 2
    assert any("unit" in path for path in file_paths)
    assert any("integration" in path for path in file_paths)


@pytest.mark.asyncio
async def test_get_all_files_empty(file_writer):
    """Test getting all files when no files written."""
    session_id = "test-session"

    files = await file_writer.get_all_files(session_id)

    assert files == {}


@pytest.mark.asyncio
async def test_get_all_files_after_writes(file_writer):
    """Test getting all files after writing."""
    session_id = "test-session"

    await file_writer.write_prd(session_id, "# PRD")
    await file_writer.write_architecture(session_id, "# Arch")
    await file_writer.write_code(session_id, {"main.py": "code"})
    await file_writer.write_tests(session_id, {"test_main.py": "test"})

    files = await file_writer.get_all_files(session_id)

    assert len(files) == 4
    assert any("PRD" in path or "prd" in path for path in files.keys())
    assert any("arch" in path.lower() for path in files.keys())
    assert any("main.py" in path for path in files.keys())
    assert any("test_" in path for path in files.keys())


@pytest.mark.asyncio
async def test_get_all_files_content(file_writer):
    """Test that get_all_files returns file contents."""
    session_id = "test-session"

    prd_content = "# PRD\nFeatures: ..."
    await file_writer.write_prd(session_id, prd_content)

    files = await file_writer.get_all_files(session_id)

    assert len(files) > 0
    assert any("Features: ..." in content for content in files.values())


@pytest.mark.asyncio
async def test_create_zip(file_writer):
    """Test creating zip file."""
    session_id = "test-session"

    await file_writer.write_code(session_id, {"main.py": "code"})
    await file_writer.write_tests(session_id, {"test_main.py": "test"})

    zip_path = await file_writer.create_zip(session_id)

    assert zip_path is not None
    assert zip_path.endswith(".zip")
    assert session_id in zip_path
    assert os.path.exists(zip_path)


@pytest.mark.asyncio
async def test_create_zip_all_files(file_writer):
    """Test creating zip includes all files."""
    session_id = "test-session"

    await file_writer.write_prd(session_id, "# PRD")
    await file_writer.write_architecture(session_id, "# Arch")
    await file_writer.write_code(session_id, {"main.py": "code"})
    await file_writer.write_tests(session_id, {"test_main.py": "test"})

    zip_path = await file_writer.create_zip(session_id)

    assert os.path.exists(zip_path)

    import zipfile

    with zipfile.ZipFile(zip_path, "r") as zf:
        file_list = zf.namelist()
        assert len(file_list) == 4


@pytest.mark.asyncio
async def test_multiple_sessions_isolated(file_writer):
    """Test that multiple sessions are isolated."""
    session1 = "session-1"
    session2 = "session-2"

    await file_writer.write_prd(session1, "# PRD 1")
    await file_writer.write_prd(session2, "# PRD 2")

    files1 = await file_writer.get_all_files(session1)
    files2 = await file_writer.get_all_files(session2)

    assert len(files1) == 1
    assert len(files2) == 1
    assert "# PRD 1" in files1.values()
    assert "# PRD 2" in files2.values()


@pytest.mark.asyncio
async def test_overwrite_existing_files(file_writer):
    """Test that writing overwrites existing files."""
    session_id = "test-session"

    await file_writer.write_code(session_id, {"main.py": "old code"})

    file_paths = await file_writer.write_code(session_id, {"main.py": "new code"})

    assert len(file_paths) == 1

    with open(file_paths[0], "r") as f:
        content = f.read()
        assert content == "new code"


@pytest.mark.asyncio
async def test_feature_based_organization(file_writer):
    """Test that files are organized by feature/module."""
    session_id = "test-session"

    code_files = {
        "tasks/models.py": "Task model",
        "tasks/api.py": "Task API",
        "users/models.py": "User model",
        "users/api.py": "User API",
    }

    file_paths = await file_writer.write_code(session_id, code_files)

    assert len(file_paths) == 4

    tasks_files = [p for p in file_paths if "tasks" in p]
    users_files = [p for p in file_paths if "users" in p]

    assert len(tasks_files) == 2
    assert len(users_files) == 2
