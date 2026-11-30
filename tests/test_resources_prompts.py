"""Tests for MCP resources and prompts."""

import json
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from file_reader.config import Settings
from file_reader.prompts import register_prompts
from file_reader.resources import register_resources


@pytest.fixture
def resource_prompt_env(tmp_path: Path):
    """Set up test environment for resources and prompts."""
    root = tmp_path / "resources_root"
    root.mkdir()

    f1 = root / "sample.txt"
    f1.write_text("Test content", encoding="utf-8")

    sub = root / "sub"
    sub.mkdir()
    f2 = sub / "nested.txt"
    f2.write_text("Nested content", encoding="utf-8")

    settings = Settings(
        allowed_roots=[root],
        max_file_size_mb=10,
        max_search_results=50,
        max_directory_depth=3,
    )

    mcp = FastMCP("test-resources-prompts")
    register_resources(mcp, settings=settings)
    register_prompts(mcp)

    return {
        "mcp": mcp,
        "root": root,
        "settings": settings,
    }


@pytest.mark.asyncio
async def test_resource_filesystem_info(resource_prompt_env):
    """Test reading filesystem://info resource."""
    mcp: FastMCP = resource_prompt_env["mcp"]
    res_entry = mcp._resource_manager._resources.get("filesystem://info")
    assert res_entry is not None

    content = await res_entry.fn()
    data = json.loads(content)
    assert data["name"] == "Smart File Reader MCP Server"
    assert "version" in data
    assert data["max_file_size_mb"] == 10
    assert data["max_search_results"] == 50


@pytest.mark.asyncio
async def test_resource_allowed_roots(resource_prompt_env):
    """Test reading filesystem://allowed-roots resource."""
    mcp: FastMCP = resource_prompt_env["mcp"]
    res_entry = mcp._resource_manager._resources.get("filesystem://allowed-roots")
    assert res_entry is not None

    content = await res_entry.fn()
    data = json.loads(content)
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["exists"] is True
    assert data[0]["is_directory"] is True


@pytest.mark.asyncio
async def test_resource_statistics(resource_prompt_env):
    """Test reading filesystem://statistics resource."""
    mcp: FastMCP = resource_prompt_env["mcp"]
    res_entry = mcp._resource_manager._resources.get("filesystem://statistics")
    assert res_entry is not None

    content = await res_entry.fn()
    data = json.loads(content)
    assert data["roots_monitored"] == 1
    assert data["total_files"] == 2
    assert data["total_directories"] == 1
    assert data["total_size_bytes"] > 0


def test_prompt_file_analysis_assistant(resource_prompt_env):
    """Test calling file_analysis_assistant prompt."""
    mcp: FastMCP = resource_prompt_env["mcp"]
    prompt_entry = mcp._prompt_manager._prompts.get("file_analysis_assistant")
    assert prompt_entry is not None

    text = prompt_entry.fn(path="test.py", focus="security")
    assert "Target file: `test.py`" in text
    assert "SECURITY" in text
    assert "read_file" in text


def test_prompt_directory_analysis_assistant(resource_prompt_env):
    """Test calling directory_analysis_assistant prompt."""
    mcp: FastMCP = resource_prompt_env["mcp"]
    prompt_entry = mcp._prompt_manager._prompts.get("directory_analysis_assistant")
    assert prompt_entry is not None

    text = prompt_entry.fn(directory="src", max_depth=4)
    assert "Target directory: `src`" in text
    assert "depth: 4" in text
    assert "get_directory_tree" in text
