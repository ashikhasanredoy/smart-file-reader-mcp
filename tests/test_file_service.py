"""Tests for file service layer operations."""

from pathlib import Path

import pytest

from file_reader.config import Settings
from file_reader.file_service import FileService
from file_reader.security import SecurityManager


@pytest.fixture
def service_env(tmp_path: Path):
    """Create a structured test directory tree."""
    root = tmp_path / "data_root"
    root.mkdir()

    # Create test text file
    file1 = root / "sample.txt"
    sample_text = "Line 1: Hello\nLine 2: World\nLine 3: Python\nLine 4: MCP\n"
    file1.write_text(sample_text, encoding="utf-8")

    # Create second text file
    file2 = root / "notes.md"
    file2.write_text("# Notes\nSome key information about MCP.\n", encoding="utf-8")

    # Create subdirectories
    sub1 = root / "subdir1"
    sub1.mkdir()
    sub_file1 = sub1 / "nested.txt"
    sub_file1.write_text("Nested hello here\nSecond line\n", encoding="utf-8")

    sub2 = sub1 / "deep"
    sub2.mkdir()
    deep_file = sub2 / "deep.txt"
    deep_file.write_text("Deeply nested file content", encoding="utf-8")

    # Create binary file
    binary_file = root / "image.bin"
    binary_file.write_bytes(b"\x00\x01\x02\xff\xfe\xfd\x80\x90")

    # Create large file (2MB)
    large_file = root / "large_2mb.dat"
    with open(large_file, "wb") as f:
        f.seek(2 * 1024 * 1024 - 1)
        f.write(b"X")

    settings = Settings(
        allowed_roots=[root],
        max_file_size_mb=10,
        max_search_results=20,
        max_directory_depth=4,
        enable_hidden_files=False,
    )
    security = SecurityManager(settings=settings)
    service = FileService(security=security, settings=settings)

    return {
        "root": root,
        "file1": file1,
        "file2": file2,
        "sub1": sub1,
        "sub_file1": sub_file1,
        "deep_file": deep_file,
        "binary_file": binary_file,
        "large_file": large_file,
        "service": service,
    }


@pytest.mark.asyncio
async def test_read_file(service_env):
    """Test reading text file content."""
    service: FileService = service_env["service"]
    content, lines, size = await service.read_file("sample.txt")
    assert "Line 1: Hello" in content
    assert lines == 4
    assert size > 0


@pytest.mark.asyncio
async def test_read_file_binary_fails(service_env):
    """Test reading binary file raises clear ValueError."""
    service: FileService = service_env["service"]
    with pytest.raises(ValueError, match="cannot be read as UTF-8 text"):
        await service.read_file("image.bin")


@pytest.mark.asyncio
async def test_read_file_lines(service_env):
    """Test reading line range."""
    service: FileService = service_env["service"]
    content, lines_returned, total_lines = await service.read_file_lines("sample.txt", 2, 3)
    assert content == "Line 2: World\nLine 3: Python\n"
    assert lines_returned == 2
    assert total_lines == 4


@pytest.mark.asyncio
async def test_read_file_lines_invalid_range(service_env):
    """Test invalid line ranges raise ValueError."""
    service: FileService = service_env["service"]
    with pytest.raises(ValueError):
        await service.read_file_lines("sample.txt", 0, 2)

    with pytest.raises(ValueError):
        await service.read_file_lines("sample.txt", 5, 2)


@pytest.mark.asyncio
async def test_list_files(service_env):
    """Test listing files in directory."""
    service: FileService = service_env["service"]
    items = await service.list_files(str(service_env["root"]))
    names = [i.name for i in items]
    assert "sample.txt" in names
    assert "notes.md" in names
    assert "subdir1" in names
    # Verify directories come before files or are sorted properly
    sub1_item = next(i for i in items if i.name == "subdir1")
    assert sub1_item.is_directory is True


@pytest.mark.asyncio
async def test_search_files(service_env):
    """Test wildcard search by filename."""
    service: FileService = service_env["service"]
    results = await service.search_files(str(service_env["root"]), "*.txt")
    names = [r.name for r in results]
    assert "sample.txt" in names
    assert "nested.txt" in names
    assert "deep.txt" in names
    assert "notes.md" not in names


@pytest.mark.asyncio
async def test_search_file_content(service_env):
    """Test searching text inside file content."""
    service: FileService = service_env["service"]
    matches = await service.search_file_content(str(service_env["root"]), "MCP")
    assert len(matches) >= 2
    match_texts = [m.line_text for m in matches]
    assert any("Line 4: MCP" in t for t in match_texts)
    assert any("Some key information about MCP." in t for t in match_texts)


@pytest.mark.asyncio
async def test_get_file_info(service_env):
    """Test retrieving file metadata."""
    service: FileService = service_env["service"]
    info = await service.get_file_info("sample.txt")
    assert info.name == "sample.txt"
    assert info.extension == ".txt"
    assert info.size_bytes > 0
    assert info.is_readable is True
    assert info.size_human != ""


@pytest.mark.asyncio
async def test_get_file_preview(service_env):
    """Test file preview truncation and reporting."""
    service: FileService = service_env["service"]
    preview = await service.get_file_preview("sample.txt", max_chars=14)
    assert preview.chars_returned == 14
    assert preview.is_truncated is True
    assert preview.content == "Line 1: Hello\n"

    # Full preview without truncation
    preview_full = await service.get_file_preview("sample.txt", max_chars=1000)
    assert preview_full.is_truncated is False


@pytest.mark.asyncio
async def test_get_directory_tree(service_env):
    """Test directory tree generation."""
    service: FileService = service_env["service"]
    tree = await service.get_directory_tree(str(service_env["root"]), max_depth=3)
    assert "data_root/" in tree
    assert "subdir1/" in tree
    assert "sample.txt" in tree


@pytest.mark.asyncio
async def test_get_directory_size(service_env):
    """Test directory size calculation."""
    service: FileService = service_env["service"]
    res = await service.get_directory_size(str(service_env["root"]))
    assert res.file_count >= 5
    assert res.directory_count >= 2
    assert res.total_size_bytes >= 2 * 1024 * 1024  # Includes 2MB file


@pytest.mark.asyncio
async def test_find_large_files(service_env):
    """Test finding files larger than min_size_mb."""
    service: FileService = service_env["service"]
    large_files = await service.find_large_files(str(service_env["root"]), min_size_mb=1.5)
    assert len(large_files) == 1
    assert "large_2mb.dat" in large_files[0].path
    assert large_files[0].size_mb >= 1.9
