"""Configuration management for Smart File Reader MCP Server.

Uses Pydantic Settings to validate and load environment variables from .env.
"""

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load environment variables once from .env if present
load_dotenv()


def _parse_allowed_roots(val: str | list | None) -> list[Path]:
    """Parse comma-separated string or list into canonical Path objects."""
    if isinstance(val, str):
        items = [p.strip() for p in val.split(",") if p.strip()]
    elif isinstance(val, (list, tuple)):
        items = [str(p).strip() for p in val if str(p).strip()]
    else:
        items = ["~"]

    if not items:
        items = ["~"]

    roots: list[Path] = []
    for item in items:
        if item == "*":
            roots.append(Path(Path().resolve().anchor or "/"))
        else:
            roots.append(Path(item).expanduser().resolve())
    return roots


class Settings(BaseModel):
    """Application settings with simple, reliable defaults and parsing."""

    allowed_roots: list[Path] = Field(
        default_factory=lambda: _parse_allowed_roots(os.getenv("ALLOWED_ROOTS", "~")),
        description="Permitted directory roots for file operations.",
    )
    max_file_size_mb: int = Field(
        default_factory=lambda: int(os.getenv("MAX_FILE_SIZE_MB", "0")),
        ge=0,
        description="Maximum file size in MB (0 = unlimited).",
    )
    max_search_results: int = Field(
        default_factory=lambda: int(os.getenv("MAX_SEARCH_RESULTS", "100000")),
        ge=0,
        description="Maximum search results returned (0 = unlimited).",
    )
    max_directory_depth: int = Field(
        default_factory=lambda: int(os.getenv("MAX_DIRECTORY_DEPTH", "20")),
        ge=1,
        le=50,
        description="Maximum directory recursion depth for tree generation.",
    )
    enable_hidden_files: bool = Field(
        default_factory=lambda: (
            os.getenv("ENABLE_HIDDEN_FILES", "true").lower() in ("true", "1", "yes")
        ),
        description="Whether hidden files (starting with dot) are accessible.",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper(),  # type: ignore
        description="Logging level.",
    )
    mcp_transport: Literal["stdio", "sse", "streamable-http"] = Field(
        default_factory=lambda: os.getenv("MCP_TRANSPORT", "stdio").lower(),  # type: ignore
        description="MCP transport protocol (stdio for local, streamable-http or sse for remote).",
    )
    host: str = Field(
        default_factory=lambda: os.getenv("HOST", "0.0.0.0"),
        description="Host address to bind when running remote HTTP/SSE transport.",
    )
    port: int = Field(
        default_factory=lambda: int(os.getenv("PORT", "8000")),
        ge=1,
        le=65535,
        description="Port to bind when running remote HTTP/SSE transport.",
    )

    def __init__(self, **data):
        # Allow passing custom allowed_roots as a string or list
        if "allowed_roots" in data and isinstance(data["allowed_roots"], (str, list, tuple)):
            data["allowed_roots"] = _parse_allowed_roots(data["allowed_roots"])
        super().__init__(**data)

    @property
    def max_file_size_bytes(self) -> int:
        """Calculate max file size in bytes."""
        return self.max_file_size_mb * 1024 * 1024


# Cached global settings instance
settings = Settings()
