"""MCP Resource definitions for Smart File Reader MCP Server.

Provides three standard resources:
1. filesystem://info - Returns server details and operational parameters.
2. filesystem://allowed-roots - Returns the list of permitted directories.
3. filesystem://statistics - Returns aggregate statistics across all allowed roots.
"""

import asyncio
import json
import os
import platform
import sys

from mcp.server.fastmcp import FastMCP

from file_reader import __version__
from file_reader.config import Settings
from file_reader.config import settings as default_settings


def register_resources(
    mcp: FastMCP,
    settings: Settings | None = None,
) -> None:
    """Register MCP resources on the FastMCP instance."""
    cfg = settings or default_settings

    @mcp.resource("filesystem://info")
    async def get_filesystem_info() -> str:
        """Return server information, runtime environment, and operational limits."""
        info = {
            "name": "Smart File Reader MCP Server",
            "version": __version__,
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "max_file_size_mb": cfg.max_file_size_mb,
            "max_search_results": cfg.max_search_results,
            "max_directory_depth": cfg.max_directory_depth,
            "enable_hidden_files": cfg.enable_hidden_files,
            "log_level": cfg.log_level,
        }
        return json.dumps(info, indent=2)

    @mcp.resource("filesystem://allowed-roots")
    async def get_allowed_roots() -> str:
        """Return the list of configured allowed directory roots."""
        roots_info = [
            {
                "path": str(root),
                "exists": root.exists(),
                "is_directory": root.is_dir(),
            }
            for root in cfg.allowed_roots
        ]
        return json.dumps(roots_info, indent=2)

    @mcp.resource("filesystem://statistics")
    async def get_filesystem_statistics() -> str:
        """Return filesystem statistics across all allowed directory roots."""

        def _gather_stats() -> dict:
            total_files = 0
            total_dirs = 0
            total_bytes = 0

            for root in cfg.allowed_roots:
                if not root.exists() or not root.is_dir():
                    continue

                for dirpath, dirs, files in os.walk(root):
                    if not cfg.enable_hidden_files:
                        dirs[:] = [d for d in dirs if not d.startswith(".")]

                    total_dirs += len(dirs)
                    for f in files:
                        if not cfg.enable_hidden_files and f.startswith("."):
                            continue
                        try:
                            fp = os.path.join(dirpath, f)
                            total_bytes += os.path.getsize(fp)
                            total_files += 1
                        except OSError:
                            continue

            # Format total size
            if total_bytes < 1024:
                human_size = f"{total_bytes} B"
            elif total_bytes < 1024 * 1024:
                human_size = f"{total_bytes / 1024:.2f} KB"
            else:
                human_size = f"{total_bytes / (1024 * 1024):.2f} MB"

            return {
                "roots_monitored": len(cfg.allowed_roots),
                "total_files": total_files,
                "total_directories": total_dirs,
                "total_size_bytes": total_bytes,
                "total_size_human": human_size,
            }

        stats = await asyncio.to_thread(_gather_stats)
        return json.dumps(stats, indent=2)
