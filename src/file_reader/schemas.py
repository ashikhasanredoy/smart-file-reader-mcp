"""Pydantic schemas and data transfer objects for the file reader MCP server."""

from datetime import datetime

from pydantic import BaseModel, Field


class FileItem(BaseModel):
    """Information for a file or directory item."""

    name: str = Field(description="Name of the file or directory.")
    path: str = Field(description="Path relative to the queried root or safe path.")
    is_directory: bool = Field(description="True if this item is a directory.")
    size_bytes: int = Field(description="File size in bytes (0 for directories).")
    extension: str = Field(default="", description="File extension with leading dot.")


class FileInfo(BaseModel):
    """Detailed file metadata."""

    name: str = Field(description="Filename with extension.")
    extension: str = Field(description="File extension.")
    size_bytes: int = Field(description="Size in bytes.")
    size_human: str = Field(description="Human-readable size format (e.g. 1.2 MB).")
    created_at: datetime = Field(description="Creation or metadata change timestamp.")
    modified_at: datetime = Field(description="Last modified timestamp.")
    is_readable: bool = Field(description="Whether the file can be read.")


class FileContentResult(BaseModel):
    """Result of reading a file's content."""

    path: str = Field(description="Path of the file.")
    content: str = Field(description="Text content of the file.")
    total_lines: int = Field(description="Total number of lines in the file.")
    total_bytes: int = Field(description="Total bytes read.")


class FilePreviewResult(BaseModel):
    """Result of previewing a file."""

    path: str = Field(description="Path of the file.")
    content: str = Field(description="Preview text content.")
    chars_returned: int = Field(description="Number of characters in the preview.")
    is_truncated: bool = Field(description="Whether the preview was truncated.")
    total_file_size_bytes: int = Field(description="Total size of the file on disk.")


class ContentSearchMatch(BaseModel):
    """A single match found when searching file contents."""

    path: str = Field(description="Path of the file containing the match.")
    line_number: int = Field(description="1-based line number of the match.")
    line_text: str = Field(description="The text of the line containing the match.")


class DirectorySizeResult(BaseModel):
    """Statistics for directory size calculation."""

    path: str = Field(description="Directory path.")
    total_size_bytes: int = Field(description="Total aggregated size of all files in bytes.")
    total_size_human: str = Field(description="Human-readable total size.")
    file_count: int = Field(description="Total number of files.")
    directory_count: int = Field(description="Total number of subdirectories.")


class LargeFileItem(BaseModel):
    """Representation of a large file."""

    path: str = Field(description="Path of the file.")
    size_bytes: int = Field(description="Size in bytes.")
    size_mb: float = Field(description="Size in megabytes.")
