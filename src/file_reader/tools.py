"""MCP tool definitions for Smart File Reader MCP Server.

Implements the 10 tools required by the MCP specification:
1. read_file(path)
2. read_file_lines(path, start_line, end_line)
3. list_files(directory)
4. search_files(directory, pattern)
5. search_file_content(directory, query)
6. get_file_info(path)
7. get_file_preview(path, max_chars)
8. get_directory_tree(directory, max_depth)
9. get_directory_size(directory)
10. find_large_files(directory, min_size_mb)
"""

import json

from mcp.server.fastmcp import FastMCP

from file_reader.file_service import FileService
from file_reader.file_service import file_service as default_file_service
from file_reader.security import SecurityError


def register_tools(mcp: FastMCP, service: FileService | None = None) -> None:
    """Register all 10 MCP tools onto the given FastMCP instance."""
    fs = service or default_file_service

    @mcp.tool()
    async def read_file(path: str) -> str:
        """Read the full text content of a file within allowed directories.

        Args:
            path: Relative or absolute path to the file.
        """
        try:
            content, total_lines, total_bytes = await fs.read_file(path)
            return content
        except (SecurityError, FileNotFoundError, ValueError, OSError) as err:
            return f"Error reading file '{path}': {err}"

    @mcp.tool()
    async def read_file_lines(path: str, start_line: int, end_line: int) -> str:
        """Read a specific range of lines from a text file (1-based line indexing).

        Args:
            path: Relative or absolute path to the file.
            start_line: 1-based start line index.
            end_line: 1-based end line index (inclusive).
        """
        try:
            content, count, total = await fs.read_file_lines(path, start_line, end_line)
            return content
        except (SecurityError, FileNotFoundError, ValueError, OSError) as err:
            return f"Error reading lines from '{path}': {err}"

    @mcp.tool()
    async def list_files(directory: str = ".") -> str:
        """List files and subdirectories in a directory with names, sizes, and types.

        Args:
            directory: Directory path to list (defaults to current root directory).
        """
        try:
            items = await fs.list_files(directory)
            result = [item.model_dump() for item in items]
            return json.dumps(result, indent=2)
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error listing directory '{directory}': {err}"

    @mcp.tool()
    async def search_files(directory: str, pattern: str) -> str:
        """Search for files and folders matching a wildcard pattern (e.g. '*.py', 'test_*').

        Args:
            directory: Directory to search inside.
            pattern: Wildcard search pattern.
        """
        try:
            matches = await fs.search_files(directory, pattern)
            result = [match.model_dump() for match in matches]
            return json.dumps(result, indent=2)
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error searching files in '{directory}': {err}"

    @mcp.tool()
    async def search_file_content(directory: str, query: str) -> str:
        """Search for text inside supported UTF-8 files in a directory.

        Args:
            directory: Directory to search within.
            query: Text string to search for.
        """
        try:
            matches = await fs.search_file_content(directory, query)
            result = [match.model_dump() for match in matches]
            return json.dumps(result, indent=2)
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error searching file content in '{directory}': {err}"

    @mcp.tool()
    async def get_file_info(path: str) -> str:
        """Get metadata about a file (name, extension, size, formatted size, timestamps).

        Args:
            path: Relative or absolute path to the file.
        """
        try:
            info = await fs.get_file_info(path)
            # Serialize datetime to ISO format
            return json.dumps(info.model_dump(mode="json"), indent=2)
        except (SecurityError, FileNotFoundError, OSError) as err:
            return f"Error retrieving info for '{path}': {err}"

    @mcp.tool()
    async def get_file_preview(path: str, max_chars: int = 500) -> str:
        """Return a limited preview of file contents and whether content was truncated.

        Args:
            path: Relative or absolute path to the file.
            max_chars: Maximum characters to return (default 500).
        """
        try:
            preview = await fs.get_file_preview(path, max_chars)
            return json.dumps(preview.model_dump(), indent=2)
        except (SecurityError, FileNotFoundError, ValueError, OSError) as err:
            return f"Error generating preview for '{path}': {err}"

    @mcp.tool()
    async def get_directory_tree(directory: str = ".", max_depth: int = 3) -> str:
        """Generate a formatted ASCII tree structure of a directory up to max_depth.

        Args:
            directory: Directory to visualize.
            max_depth: Maximum recursion depth (default 3).
        """
        try:
            tree = await fs.get_directory_tree(directory, max_depth)
            return tree
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error generating tree for '{directory}': {err}"

    @mcp.tool()
    async def get_directory_size(directory: str = ".") -> str:
        """Calculate total folder size and return file and folder counts.

        Args:
            directory: Directory path to measure.
        """
        try:
            size_result = await fs.get_directory_size(directory)
            return json.dumps(size_result.model_dump(), indent=2)
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error calculating directory size for '{directory}': {err}"

    @mcp.tool()
    async def find_large_files(directory: str = ".", min_size_mb: float = 1.0) -> str:
        """Find files larger than min_size_mb sorted in descending order by size.

        Args:
            directory: Directory to scan.
            min_size_mb: Minimum file size in megabytes to include.
        """
        try:
            files = await fs.find_large_files(directory, min_size_mb)
            result = [f.model_dump() for f in files]
            return json.dumps(result, indent=2)
        except (SecurityError, FileNotFoundError, NotADirectoryError, OSError) as err:
            return f"Error finding large files in '{directory}': {err}"
