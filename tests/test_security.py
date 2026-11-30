"""Tests for configuration and security validation."""

from pathlib import Path

import pytest

from file_reader.config import Settings
from file_reader.security import (
    DisallowedPathError,
    FileSizeLimitError,
    HiddenFileError,
    SecurityManager,
    SymlinkEscapeError,
)


@pytest.fixture
def test_env(tmp_path: Path):
    """Set up a test environment with root directory, files, and subdirectories."""
    root_dir = tmp_path / "allowed_root"
    root_dir.mkdir()

    outside_dir = tmp_path / "outside_root"
    outside_dir.mkdir()

    # Normal sample files
    sample_file = root_dir / "sample.txt"
    sample_file.write_text("Hello world", encoding="utf-8")

    sub_dir = root_dir / "subdir"
    sub_dir.mkdir()
    nested_file = sub_dir / "nested.txt"
    nested_file.write_text("Nested content", encoding="utf-8")

    # Hidden file
    hidden_file = root_dir / ".hidden.txt"
    hidden_file.write_text("Secret content", encoding="utf-8")

    # Large file simulation (15MB)
    large_file = root_dir / "large.bin"
    # Create sparse file
    with open(large_file, "wb") as f:
        f.seek(15 * 1024 * 1024 - 1)
        f.write(b"\0")

    # Outside file
    outside_file = outside_dir / "secret.txt"
    outside_file.write_text("External secret", encoding="utf-8")

    # Symlink inside root pointing outside
    symlink_outside = root_dir / "symlink_outside.txt"
    try:
        symlink_outside.symlink_to(outside_file)
    except OSError:
        pass  # In case platform restricts symlinks

    # Symlink inside root pointing inside
    symlink_inside = root_dir / "symlink_inside.txt"
    try:
        symlink_inside.symlink_to(sample_file)
    except OSError:
        pass

    settings = Settings(
        allowed_roots=[root_dir],
        max_file_size_mb=10,
        max_search_results=50,
        max_directory_depth=3,
        enable_hidden_files=False,
        log_level="DEBUG",
    )
    security = SecurityManager(settings=settings)

    return {
        "root_dir": root_dir,
        "outside_dir": outside_dir,
        "sample_file": sample_file,
        "nested_file": nested_file,
        "hidden_file": hidden_file,
        "large_file": large_file,
        "outside_file": outside_file,
        "symlink_outside": symlink_outside,
        "symlink_inside": symlink_inside,
        "settings": settings,
        "security": security,
    }


def test_allowed_path_success(test_env):
    """Test validating an existing safe file within allowed roots."""
    sec: SecurityManager = test_env["security"]
    sample_file: Path = test_env["sample_file"]

    validated = sec.validate_path(sample_file)
    assert validated == sample_file.resolve()


def test_relative_path_resolution(test_env):
    """Test resolving relative path inside allowed root."""
    sec: SecurityManager = test_env["security"]
    sample_file: Path = test_env["sample_file"]

    validated = sec.validate_path("sample.txt")
    assert validated == sample_file.resolve()


def test_path_traversal_prevention(test_env):
    """Test path traversal with ../ cannot access outside files."""
    sec: SecurityManager = test_env["security"]

    with pytest.raises(DisallowedPathError):
        sec.validate_path("../outside_root/secret.txt")

    with pytest.raises(DisallowedPathError):
        sec.validate_path("/etc/passwd")


def test_hidden_file_restriction(test_env):
    """Test hidden files are blocked when enable_hidden_files is False."""
    sec: SecurityManager = test_env["security"]
    hidden_file: Path = test_env["hidden_file"]

    with pytest.raises(HiddenFileError):
        sec.validate_path(hidden_file)


def test_hidden_file_allowed_when_enabled(test_env):
    """Test hidden files can be accessed when enable_hidden_files is True."""
    custom_settings = Settings(
        allowed_roots=[test_env["root_dir"]],
        enable_hidden_files=True,
    )
    sec = SecurityManager(settings=custom_settings)
    hidden_file: Path = test_env["hidden_file"]

    validated = sec.validate_path(hidden_file)
    assert validated == hidden_file.resolve()


def test_file_size_limit_exceeded(test_env):
    """Test file exceeding max_file_size_mb is rejected when check_file_size=True."""
    sec: SecurityManager = test_env["security"]
    large_file: Path = test_env["large_file"]

    with pytest.raises(FileSizeLimitError):
        sec.validate_path(large_file, check_file_size=True)


def test_symlink_escape_blocked(test_env):
    """Test symlinks pointing outside allowed root are rejected."""
    sec: SecurityManager = test_env["security"]
    symlink_outside: Path = test_env["symlink_outside"]

    if not symlink_outside.exists():
        pytest.skip("Symlink creation not supported on this platform")

    with pytest.raises((SymlinkEscapeError, DisallowedPathError)):
        sec.validate_path(symlink_outside)


def test_symlink_within_root_allowed(test_env):
    """Test safe symlinks within allowed root are accepted."""
    sec: SecurityManager = test_env["security"]
    symlink_inside: Path = test_env["symlink_inside"]

    if not symlink_inside.exists():
        pytest.skip("Symlink creation not supported on this platform")

    validated = sec.validate_path(symlink_inside)
    assert validated == test_env["sample_file"].resolve()


def test_nonexistent_file_raises_error(test_env):
    """Test validating non-existent file raises FileNotFoundError when must_exist=True."""
    sec: SecurityManager = test_env["security"]
    with pytest.raises(FileNotFoundError):
        sec.validate_path("non_existent_file.txt", must_exist=True)


def test_settings_parser_with_comma_separated_string(tmp_path: Path):
    """Test allowed_roots parser handles comma-separated strings."""
    dir1 = tmp_path / "dir1"
    dir2 = tmp_path / "dir2"
    dir1.mkdir()
    dir2.mkdir()

    s = Settings(allowed_roots=f"{dir1},{dir2}")
    assert s.allowed_roots == [dir1.resolve(), dir2.resolve()]
