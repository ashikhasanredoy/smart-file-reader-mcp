"""Security enforcement and path validation for the Smart File Reader MCP Server.

Prevents:
- Directory traversal attacks (../, absolute escaped paths)
- Symlink escapes pointing outside allowed roots
- Accessing hidden files when disallowed
- Exceeding file size boundaries
- Reading files outside permitted allowed directory roots
"""

from pathlib import Path

from file_reader.config import Settings
from file_reader.config import settings as default_settings


class SecurityError(Exception):
    """Base exception for all security boundary violations."""


class PathTraversalError(SecurityError):
    """Raised when a path attempts directory traversal outside allowed roots."""


class DisallowedPathError(SecurityError):
    """Raised when a path is not located within any allowed root directory."""


class SymlinkEscapeError(SecurityError):
    """Raised when a symlink resolves to a target outside the allowed roots."""


class HiddenFileError(SecurityError):
    """Raised when access to a hidden file is denied by policy."""


class FileSizeLimitError(SecurityError):
    """Raised when a file exceeds the maximum allowed size limit."""


class SecurityManager:
    """Validates and enforces security constraints on filesystem access."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or default_settings

    @property
    def allowed_roots(self) -> list[Path]:
        """Return list of allowed root paths, resolved."""
        return self.settings.allowed_roots

    def validate_path(
        self,
        target_path: str | Path,
        must_exist: bool = True,
        check_file_size: bool = False,
    ) -> Path:
        """Validate a path against all security boundaries.

        Args:
            target_path: Relative or absolute path string or Path object.
            must_exist: If True, raises FileNotFoundError if path does not exist.
            check_file_size: If True, checks that file size does not exceed max limit.

        Returns:
            Resolved, canonical Path safe for operations.

        Raises:
            DisallowedPathError: If path falls outside configured roots.
            SymlinkEscapeError: If symlink points outside allowed roots.
            HiddenFileError: If path contains hidden components and hidden files disabled.
            FileSizeLimitError: If file exceeds configured max size.
            FileNotFoundError: If must_exist is True and path does not exist.
        """
        raw_path = Path(target_path).expanduser()

        # If path is relative, try to resolve against the first allowed root if not already anchored
        if not raw_path.is_absolute():
            # Check if it resolves within any allowed root
            matched_root: Path | None = None
            for root in self.allowed_roots:
                candidate = (root / raw_path).resolve()
                if self._is_subpath(candidate, root):
                    matched_root = root
                    resolved_path = candidate
                    break

            if matched_root is None:
                # Fall back to resolving against first root
                primary_root = self.allowed_roots[0]
                resolved_path = (primary_root / raw_path).resolve()
        else:
            resolved_path = raw_path.resolve()

        # Check allowed root confinement first to ensure path traversal is identified
        if not self._is_within_allowed_roots(resolved_path):
            raise DisallowedPathError(
                f"Access denied: Path '{target_path}' is outside the allowed directories."
            )

        # Check existence
        if must_exist and not resolved_path.exists():
            raise FileNotFoundError(f"Path does not exist: {target_path}")

        # Check symlink target escapes
        # When raw_path is a symlink, resolve() already follows it.
        # We verify that the resolved destination is still inside allowed roots.
        if raw_path.is_symlink():
            try:
                symlink_target = raw_path.resolve(strict=must_exist)
                if not self._is_within_allowed_roots(symlink_target):
                    raise SymlinkEscapeError(
                        f"Access denied: Symlink '{target_path}' points outside allowed roots."
                    )
            except (OSError, RuntimeError) as err:
                raise SymlinkEscapeError(f"Symlink resolution failed: {err}") from err

        # Check hidden file restrictions
        if not self.settings.enable_hidden_files:
            if self._is_hidden_path(resolved_path):
                raise HiddenFileError(
                    f"Access denied: Hidden file or directory '{target_path}' is not permitted."
                )

        # Check file size limit if requested and path is a file
        if check_file_size and resolved_path.is_file():
            self.validate_file_size(resolved_path)

        return resolved_path

    def validate_file_size(self, path: Path) -> None:
        """Validate that the file size is within limits (0 means unlimited).

        Raises:
            FileSizeLimitError: If file size exceeds configured maximum.
        """
        if self.settings.max_file_size_mb == 0:
            return

        try:
            stat_res = path.stat()
            if stat_res.st_size > self.settings.max_file_size_bytes:
                size_mb = stat_res.st_size / (1024 * 1024)
                raise FileSizeLimitError(
                    f"File '{path.name}' size ({size_mb:.2f} MB) exceeds limit of "
                    f"{self.settings.max_file_size_mb} MB."
                )
        except OSError as err:
            raise SecurityError(f"Unable to read file statistics: {err}") from err

    def _is_within_allowed_roots(self, path: Path) -> bool:
        """Check if path is contained within any of the configured allowed roots."""
        return any(self._is_subpath(path, root) for root in self.allowed_roots)

    @staticmethod
    def _is_subpath(target: Path, root: Path) -> bool:
        """Return True if target is root or a descendant of root."""
        try:
            target.relative_to(root)
            return True
        except ValueError:
            return False

    @staticmethod
    def _is_hidden_path(path: Path) -> bool:
        """Check if any path component starts with a dot."""
        return any(part.startswith(".") and part not in (".", "..") for part in path.parts)


# Default security manager instance
security_manager = SecurityManager()
