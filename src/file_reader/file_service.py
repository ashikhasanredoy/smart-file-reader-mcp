"""Filesystem service for Smart File Reader MCP Server.

Provides simple, clean functions for reading, searching, and inspecting files.
Blocking disk operations run in threads using asyncio.to_thread() to keep the
asyncio event loop fast and responsive.
"""

import asyncio
import fnmatch
import math
import os
from datetime import UTC, datetime
from pathlib import Path

from pypdf import PdfReader

from file_reader.config import Settings
from file_reader.config import settings as default_settings
from file_reader.schemas import (
    ContentSearchMatch,
    DirectorySizeResult,
    FileInfo,
    FileItem,
    FilePreviewResult,
    LargeFileItem,
)
from file_reader.security import SecurityManager
from file_reader.security import security_manager as default_security


def _format_size(size_bytes: int) -> str:
    """Format bytes into a readable string (e.g. 1.25 MB)."""
    if size_bytes <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = min(int(math.log(size_bytes, 1024)), len(units) - 1)
    return f"{round(size_bytes / (1024**idx), 2)} {units[idx]}"


class FileService:
    """Core service performing all filesystem operations."""

    def __init__(
        self,
        security: SecurityManager | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.security = security or default_security
        self.settings = settings or default_settings

    def _extract_text(self, path: Path) -> str:
        """Extract text from text files or PDF documents."""
        if path.suffix.lower() == ".pdf":
            try:
                reader = PdfReader(str(path))
                pages = [
                    f"--- Page {i} ---\n{p.extract_text() or ''}"
                    for i, p in enumerate(reader.pages, 1)
                ]
                return "\n\n".join(pages)
            except Exception as err:
                raise ValueError(f"Failed to read PDF '{path.name}': {err}") from err

        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError as err:
            raise ValueError(
                f"File '{path.name}' cannot be read as UTF-8 text (binary or unsupported encoding)."
            ) from err

    def _sync_read_file(self, path: Path) -> tuple[str, int, int]:
        content = self._extract_text(path)
        lines = content.count("\n") + (1 if content and not content.endswith("\n") else 0)
        return content, lines, path.stat().st_size

    def _sync_read_lines(self, path: Path, start: int, end: int) -> tuple[str, int, int]:
        if start < 1:
            raise ValueError("start_line must be at least 1.")
        if end < start:
            raise ValueError(f"end_line ({end}) cannot be less than start_line ({start}).")

        content = self._extract_text(path)
        all_lines = content.splitlines(keepends=True)
        selected = all_lines[start - 1 : end]
        return "".join(selected), len(selected), len(all_lines)

    def _sync_list_directory(self, dir_path: Path) -> list[FileItem]:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        items: list[FileItem] = []
        for entry in os.scandir(dir_path):
            if not self.settings.enable_hidden_files and entry.name.startswith("."):
                continue
            try:
                is_dir = entry.is_dir(follow_symlinks=True)
                items.append(
                    FileItem(
                        name=entry.name,
                        path=str(Path(entry.path).resolve()),
                        is_directory=is_dir,
                        size_bytes=0 if is_dir else entry.stat(follow_symlinks=True).st_size,
                        extension="" if is_dir else Path(entry.name).suffix,
                    )
                )
            except (OSError, PermissionError):
                continue

        items.sort(key=lambda x: (not x.is_directory, x.name.lower()))
        return items

    def _sync_search_files(self, dir_path: Path, pattern: str) -> list[FileItem]:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        matches: list[FileItem] = []
        limit = self.settings.max_search_results or 100000

        for root, dirs, files in os.walk(dir_path):
            if not self.settings.enable_hidden_files:
                dirs[:] = [d for d in dirs if not d.startswith(".")]

            for name, is_dir in [(d, True) for d in dirs] + [(f, False) for f in files]:
                if not self.settings.enable_hidden_files and name.startswith("."):
                    continue
                if fnmatch.fnmatch(name, pattern):
                    p = Path(root) / name
                    try:
                        size = 0 if is_dir else p.stat().st_size
                    except OSError:
                        size = 0
                    matches.append(
                        FileItem(
                            name=name,
                            path=str(p.resolve()),
                            is_directory=is_dir,
                            size_bytes=size,
                            extension="" if is_dir else p.suffix,
                        )
                    )
                    if len(matches) >= limit:
                        return matches

        return matches

    def _sync_search_file_content(self, dir_path: Path, query: str) -> list[ContentSearchMatch]:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        matches: list[ContentSearchMatch] = []
        limit = self.settings.max_search_results or 100000
        max_size = self.settings.max_file_size_bytes

        for root, dirs, files in os.walk(dir_path):
            if not self.settings.enable_hidden_files:
                dirs[:] = [d for d in dirs if not d.startswith(".")]

            for file_name in files:
                if not self.settings.enable_hidden_files and file_name.startswith("."):
                    continue

                file_path = Path(root) / file_name
                try:
                    if max_size > 0 and file_path.stat().st_size > max_size:
                        continue
                    text = self._extract_text(file_path)
                    for idx, line in enumerate(text.splitlines(), start=1):
                        if query in line:
                            matches.append(
                                ContentSearchMatch(
                                    path=str(file_path.resolve()),
                                    line_number=idx,
                                    line_text=line.strip(),
                                )
                            )
                            if len(matches) >= limit:
                                return matches
                except (ValueError, OSError, PermissionError):
                    continue

        return matches

    def _sync_get_file_info(self, file_path: Path) -> FileInfo:
        if not file_path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")

        stat = file_path.stat()
        return FileInfo(
            name=file_path.name,
            extension=file_path.suffix,
            size_bytes=stat.st_size,
            size_human=_format_size(stat.st_size),
            created_at=datetime.fromtimestamp(stat.st_ctime, tz=UTC),
            modified_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
            is_readable=os.access(file_path, os.R_OK),
        )

    def _sync_get_preview(self, file_path: Path, max_chars: int) -> FilePreviewResult:
        if not file_path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")
        if max_chars < 1:
            raise ValueError("max_chars must be at least 1.")

        text = self._extract_text(file_path)
        preview = text[:max_chars]
        return FilePreviewResult(
            path=str(file_path.resolve()),
            content=preview,
            chars_returned=len(preview),
            is_truncated=len(text) > max_chars,
            total_file_size_bytes=file_path.stat().st_size,
        )

    def _sync_get_directory_tree(self, dir_path: Path, max_depth: int) -> str:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        depth_limit = min(max_depth, self.settings.max_directory_depth)
        lines = [f"{dir_path.name}/"]

        def _walk(current: Path, prefix: str, depth: int):
            if depth > depth_limit:
                return
            try:
                entries = sorted(
                    [
                        e
                        for e in current.iterdir()
                        if self.settings.enable_hidden_files or not e.name.startswith(".")
                    ],
                    key=lambda x: (not x.is_dir(), x.name.lower()),
                )
            except (OSError, PermissionError):
                lines.append(f"{prefix}└── [Permission Denied]")
                return

            for idx, entry in enumerate(entries):
                is_last = idx == len(entries) - 1
                conn = "└── " if is_last else "├── "
                sub_p = "    " if is_last else "│   "

                if entry.is_dir():
                    lines.append(f"{prefix}{conn}{entry.name}/")
                    _walk(entry, prefix + sub_p, depth + 1)
                else:
                    lines.append(f"{prefix}{conn}{entry.name}")

        _walk(dir_path, "", 1)
        return "\n".join(lines)

    def _sync_get_directory_size(self, dir_path: Path) -> DirectorySizeResult:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        total_bytes = 0
        file_count = 0
        dir_count = 0

        for root, dirs, files in os.walk(dir_path):
            if not self.settings.enable_hidden_files:
                dirs[:] = [d for d in dirs if not d.startswith(".")]

            dir_count += len(dirs)
            for f in files:
                if not self.settings.enable_hidden_files and f.startswith("."):
                    continue
                try:
                    total_bytes += (Path(root) / f).stat().st_size
                    file_count += 1
                except (OSError, PermissionError):
                    continue

        return DirectorySizeResult(
            path=str(dir_path.resolve()),
            total_size_bytes=total_bytes,
            total_size_human=_format_size(total_bytes),
            file_count=file_count,
            directory_count=dir_count,
        )

    def _sync_find_large_files(self, dir_path: Path, min_size_mb: float) -> list[LargeFileItem]:
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Path is not a directory: {dir_path}")

        min_bytes = int(min_size_mb * 1024 * 1024)
        large_files: list[LargeFileItem] = []

        for root, dirs, files in os.walk(dir_path):
            if not self.settings.enable_hidden_files:
                dirs[:] = [d for d in dirs if not d.startswith(".")]

            for f in files:
                if not self.settings.enable_hidden_files and f.startswith("."):
                    continue
                file_path = Path(root) / f
                try:
                    size = file_path.stat().st_size
                    if size >= min_bytes:
                        large_files.append(
                            LargeFileItem(
                                path=str(file_path.resolve()),
                                size_bytes=size,
                                size_mb=round(size / (1024 * 1024), 2),
                            )
                        )
                except (OSError, PermissionError):
                    continue

        large_files.sort(key=lambda x: x.size_bytes, reverse=True)
        return large_files

    # Public async API delegating to threads
    async def read_file(self, path: str) -> tuple[str, int, int]:
        p = self.security.validate_path(path, must_exist=True, check_file_size=True)
        return await asyncio.to_thread(self._sync_read_file, p)

    async def read_file_lines(self, path: str, start: int, end: int) -> tuple[str, int, int]:
        p = self.security.validate_path(path, must_exist=True, check_file_size=True)
        return await asyncio.to_thread(self._sync_read_lines, p, start, end)

    async def list_files(self, path: str) -> list[FileItem]:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_list_directory, p)

    async def search_files(self, path: str, pattern: str) -> list[FileItem]:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_search_files, p, pattern)

    async def search_file_content(self, path: str, query: str) -> list[ContentSearchMatch]:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_search_file_content, p, query)

    async def get_file_info(self, path: str) -> FileInfo:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_get_file_info, p)

    async def get_file_preview(self, path: str, max_chars: int) -> FilePreviewResult:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_get_preview, p, max_chars)

    async def get_directory_tree(self, path: str, max_depth: int) -> str:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_get_directory_tree, p, max_depth)

    async def get_directory_size(self, path: str) -> DirectorySizeResult:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_get_directory_size, p)

    async def find_large_files(self, path: str, min_size_mb: float) -> list[LargeFileItem]:
        p = self.security.validate_path(path, must_exist=True)
        return await asyncio.to_thread(self._sync_find_large_files, p, min_size_mb)


file_service = FileService()
