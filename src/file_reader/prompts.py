"""MCP Prompt definitions for Smart File Reader MCP Server.

Provides two reusable prompts:
1. file_analysis_assistant: Prompt for analyzing and reviewing a specific file's content.
2. directory_analysis_assistant: Prompt for analyzing directory structure and project organization.
"""

from mcp.server.fastmcp import FastMCP


def register_prompts(mcp: FastMCP) -> None:
    """Register reusable prompts onto the FastMCP instance."""

    @mcp.prompt()
    def file_analysis_assistant(path: str, focus: str = "general") -> str:
        """Prompt to analyze a file's content, architecture, quality, or logic.

        Args:
            path: Path to the target file.
            focus: Analytical focus area (e.g. 'security', 'performance', 'refactoring', 'general').
        """
        return (
            "You are an expert Senior Software Engineer and Code Reviewer.\n\n"
            f"Target file: `{path}`\n"
            f"Analysis focus: **{focus.upper()}**\n\n"
            "Please perform the following steps using the available MCP tools:\n"
            f"1. Use `get_file_info(path='{path}')` to inspect file size and metadata.\n"
            f"2. Use `read_file(path='{path}')` to examine the source code.\n"
            "3. Provide a clear, structured analysis:\n"
            "   - **Purpose & Architecture**: Summary of what this file accomplishes.\n"
            "   - **Key Components**: Functions, classes, schemas, and dependencies.\n"
            f"   - **Evaluation ({focus.capitalize()})**: Strengths, edge cases, potential bugs.\n"
            "   - **Actionable Recommendations**: Clear suggestions for improvement.\n"
        )

    @mcp.prompt()
    def directory_analysis_assistant(directory: str = ".", max_depth: int = 3) -> str:
        """Prompt to inspect and summarize a directory's hierarchy and project structure.

        Args:
            directory: Root directory path to inspect.
            max_depth: Maximum directory depth to inspect.
        """
        return (
            "You are an expert Software Architect reviewing a repository structure.\n\n"
            f"Target directory: `{directory}`\n"
            f"Inspection depth: {max_depth}\n\n"
            "Please execute the following steps using the available MCP tools:\n"
            f"1. Use `get_directory_tree(directory='{directory}', max_depth={max_depth})`.\n"
            f"2. Use `get_directory_size(directory='{directory}')` for size and counts.\n"
            f"3. Use `list_files(directory='{directory}')` to inspect root configuration.\n"
            "4. Provide a structured review:\n"
            "   - **Overview**: What kind of project is this (language, framework)?\n"
            "   - **Organization**: How are modules, tests, and configs separated?\n"
            "   - **Observations**: Does structure follow standard best practices?\n"
            "   - **Recommendations**: Any clean-up or modularization suggested.\n"
        )
