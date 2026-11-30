"""Tests for MCP tool definitions."""

import json
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from file_reader.config import Settings
from file_reader.file_service import FileService
from file_reader.security import SecurityManager
from file_reader.tools import register_tools


@pytest.fixture
def mcp_server_env(tmp_path: Path):
    """Set up an isolated FastMCP server with registered tools."""
    root = tmp_path / "sandbox"
    root.mkdir()

    sample_file = root / "sample.txt"
    sample_file.write_text("Line 1: Alpha\nLine 2: Beta\nLine 3: Gamma\n", encoding="utf-8")

    sub = root / "sub"
    sub.mkdir()
    sub_file = sub / "nested.txt"
    sub_file.write_text("Hello MCP from nested!\n", encoding="utf-8")

    settings = Settings(
        allowed_roots=[root],
        max_file_size_mb=5,
        max_search_results=20,
        max_directory_depth=3,
    )
    security = SecurityManager(settings=settings)
    service = FileService(security=security, settings=settings)

    mcp = FastMCP("test-server")
    register_tools(mcp, service=service)

    return {
        "mcp": mcp,
        "root": root,
        "sample_file": sample_file,
        "sub": sub,
        "sub_file": sub_file,
        "service": service,
    }


@pytest.mark.asyncio
async def test_mcp_tool_read_file(mcp_server_env):
    """Test calling read_file tool directly through FastMCP."""
    mcp: FastMCP = mcp_server_env["mcp"]
    # FastMCP stores tools in its internal registry
    tool = mcp._tool_manager._tools.get("read_file")
    assert tool is not None
    res = await tool.fn(path="sample.txt")
    assert "Line 1: Alpha" in res


@pytest.mark.asyncio
async def test_mcp_tool_read_file_lines(mcp_server_env):
    """Test calling read_file_lines tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["read_file_lines"]
    res = await tool.fn(path="sample.txt", start_line=2, end_line=3)
    assert res == "Line 2: Beta\nLine 3: Gamma\n"


@pytest.mark.asyncio
async def test_mcp_tool_list_files(mcp_server_env):
    """Test calling list_files tool returns valid JSON."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["list_files"]
    res = await tool.fn(directory=".")
    data = json.loads(res)
    assert isinstance(data, list)
    names = [item["name"] for item in data]
    assert "sample.txt" in names
    assert "sub" in names


@pytest.mark.asyncio
async def test_mcp_tool_search_files(mcp_server_env):
    """Test search_files tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["search_files"]
    res = await tool.fn(directory=".", pattern="*.txt")
    data = json.loads(res)
    assert len(data) == 2
    names = [item["name"] for item in data]
    assert "sample.txt" in names
    assert "nested.txt" in names


@pytest.mark.asyncio
async def test_mcp_tool_search_file_content(mcp_server_env):
    """Test search_file_content tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["search_file_content"]
    res = await tool.fn(directory=".", query="Beta")
    data = json.loads(res)
    assert len(data) == 1
    assert data[0]["line_number"] == 2
    assert "Beta" in data[0]["line_text"]


@pytest.mark.asyncio
async def test_mcp_tool_get_file_info(mcp_server_env):
    """Test get_file_info tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["get_file_info"]
    res = await tool.fn(path="sample.txt")
    data = json.loads(res)
    assert data["name"] == "sample.txt"
    assert data["extension"] == ".txt"
    assert data["is_readable"] is True


@pytest.mark.asyncio
async def test_mcp_tool_get_file_preview(mcp_server_env):
    """Test get_file_preview tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["get_file_preview"]
    res = await tool.fn(path="sample.txt", max_chars=14)
    data = json.loads(res)
    assert data["is_truncated"] is True
    assert data["chars_returned"] == 14


@pytest.mark.asyncio
async def test_mcp_tool_get_directory_tree(mcp_server_env):
    """Test get_directory_tree tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["get_directory_tree"]
    res = await tool.fn(directory=".", max_depth=2)
    assert "sandbox/" in res
    assert "sub/" in res
    assert "sample.txt" in res


@pytest.mark.asyncio
async def test_mcp_tool_get_directory_size(mcp_server_env):
    """Test get_directory_size tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["get_directory_size"]
    res = await tool.fn(directory=".")
    data = json.loads(res)
    assert data["file_count"] == 2
    assert data["directory_count"] == 1


@pytest.mark.asyncio
async def test_mcp_tool_find_large_files(mcp_server_env):
    """Test find_large_files tool."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["find_large_files"]
    res = await tool.fn(directory=".", min_size_mb=0.000001)
    data = json.loads(res)
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_mcp_tool_security_error_handling(mcp_server_env):
    """Test that unauthorized traversal returns a friendly error message, not an exception."""
    mcp: FastMCP = mcp_server_env["mcp"]
    tool = mcp._tool_manager._tools["read_file"]
    res = await tool.fn(path="../../../etc/passwd")
    assert "Error reading file" in res
    assert "Access denied" in res
