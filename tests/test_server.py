"""End-to-end integration tests for the Smart File Reader MCP Server instance."""

import json
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

from file_reader.config import Settings
from file_reader.file_service import FileService
from file_reader.prompts import register_prompts
from file_reader.resources import register_resources
from file_reader.security import SecurityManager
from file_reader.tools import register_tools


@pytest.fixture
def integrated_server(tmp_path: Path):
    """Set up the integrated FastMCP server with environment isolated to tmp_path."""
    root = tmp_path / "server_root"
    root.mkdir()

    # Create dummy files
    f1 = root / "welcome.txt"
    f1.write_text("Hello from MCP Server Integration Test!\nSecond line.\n", encoding="utf-8")

    sub = root / "project"
    sub.mkdir()
    f2 = sub / "app.py"
    f2.write_text("def hello():\n    return 'world'\n", encoding="utf-8")

    settings = Settings(
        allowed_roots=[root],
        max_file_size_mb=5,
        max_search_results=50,
        max_directory_depth=4,
        log_level="DEBUG",
    )
    security = SecurityManager(settings=settings)
    service = FileService(security=security, settings=settings)

    mcp = FastMCP("integrated-test-server")
    register_tools(mcp, service=service)
    register_resources(mcp, settings=settings)
    register_prompts(mcp)

    return mcp, root


@pytest.mark.asyncio
async def test_server_tools_listing(integrated_server):
    """Verify that all 10 tools are listed on the server."""
    mcp, _ = integrated_server
    tools = await mcp.list_tools()
    tool_names = {t.name for t in tools}
    expected = {
        "read_file",
        "read_file_lines",
        "list_files",
        "search_files",
        "search_file_content",
        "get_file_info",
        "get_file_preview",
        "get_directory_tree",
        "get_directory_size",
        "find_large_files",
    }
    assert expected.issubset(tool_names)


@pytest.mark.asyncio
async def test_server_resources_listing(integrated_server):
    """Verify that all 3 resources are listed on the server."""
    mcp, _ = integrated_server
    resources = await mcp.list_resources()
    resource_uris = {str(r.uri) for r in resources}
    expected = {
        "filesystem://info",
        "filesystem://allowed-roots",
        "filesystem://statistics",
    }
    assert expected.issubset(resource_uris)


@pytest.mark.asyncio
async def test_server_prompts_listing(integrated_server):
    """Verify that all 2 prompts are listed on the server."""
    mcp, _ = integrated_server
    prompts = await mcp.list_prompts()
    prompt_names = {p.name for p in prompts}
    expected = {
        "file_analysis_assistant",
        "directory_analysis_assistant",
    }
    assert expected.issubset(prompt_names)


@pytest.mark.asyncio
async def test_server_call_tool_read_file(integrated_server):
    """Verify calling read_file tool through server."""
    mcp, _ = integrated_server
    content_list, _ = await mcp.call_tool("read_file", {"path": "welcome.txt"})
    assert len(content_list) > 0
    assert "Hello from MCP Server Integration Test!" in content_list[0].text


@pytest.mark.asyncio
async def test_server_call_tool_search_content(integrated_server):
    """Verify calling search_file_content tool through server."""
    mcp, _ = integrated_server
    content_list, _ = await mcp.call_tool(
        "search_file_content", {"directory": ".", "query": "hello"}
    )
    assert len(content_list) > 0
    matches = json.loads(content_list[0].text)
    assert len(matches) >= 1
    assert "app.py" in matches[0]["path"]


@pytest.mark.asyncio
async def test_server_read_resource_info(integrated_server):
    """Verify reading filesystem://info resource through server."""
    mcp, _ = integrated_server
    contents = await mcp.read_resource("filesystem://info")
    assert len(contents) > 0
    data = json.loads(contents[0].content)
    assert data["name"] == "Smart File Reader MCP Server"
    assert data["max_file_size_mb"] == 5


@pytest.mark.asyncio
async def test_server_get_prompt_file_analysis(integrated_server):
    """Verify rendering file_analysis_assistant prompt through server."""
    mcp, _ = integrated_server
    prompt = await mcp.get_prompt(
        "file_analysis_assistant", {"path": "app.py", "focus": "performance"}
    )
    assert prompt is not None
    assert len(prompt.messages) > 0
    assert "Target file: `app.py`" in prompt.messages[0].content.text
    assert "PERFORMANCE" in prompt.messages[0].content.text
