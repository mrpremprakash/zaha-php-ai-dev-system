
import os
import re
from pathlib import Path
from typing import Any


# Fixed repository location.
REPOSITORY_ROOT = Path(
    "/Users/premprakash/Desktop/projects/zaha-perfume-php-clone"
).resolve(strict=True)


# Directories excluded from all inspection.
EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "vendor",
    "node_modules",
    "uploads",
    "storage",
    "cache",
    "logs",
    "backups",
    "data",
    "sessions",
}


# Exact filenames excluded from inspection.
EXCLUDED_FILES = {
    ".env",
    "composer.lock",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "id_rsa",
    "id_ed25519",
}


# Allowed source and documentation formats.
ALLOWED_EXTENSIONS = {
    ".php",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".css",
    ".scss",
    ".html",
    ".json",
    ".md",
    ".xml",
    ".yml",
    ".yaml",
    ".txt",
    ".ini",
}


MAX_FILE_SIZE = 200_000
MAX_RESULTS = 500


# Common secret patterns. These are best-effort redactions.
SECRET_PATTERNS = [
    (
        re.compile(
            r"""(?i)\b(api[_-]?key|access[_-]?token|secret[_-]?key|"""
            r"""client[_-]?secret|password|passwd|authorization)"""
            r"""(\s*["']?\s*[:=]\s*["']?)([^"'\s,;]+)"""
        ),
        r"\1\2[REDACTED]",
    ),
    (
        re.compile(
            r"""(?i)\b(BEARER)\s+[A-Za-z0-9._~+/=-]+"""
        ),
        r"\1 [REDACTED]",
    ),
    (
        re.compile(
            r"""-----BEGIN [A-Z ]*PRIVATE KEY-----"""
            r"""[\s\S]*?"""
            r"""-----END [A-Z ]*PRIVATE KEY-----"""
        ),
        "[REDACTED PRIVATE KEY]",
    ),
]


def _validate_repository() -> None:
    """Verify that the configured repository is available."""
    if not REPOSITORY_ROOT.is_dir():
        raise RuntimeError("Repository directory is unavailable.")


def _is_excluded_name(name: str) -> bool:
    """Check whether a file or directory name is excluded."""
    if name in EXCLUDED_FILES:
        return True

    if name.startswith(".env"):
        return True

    if name.endswith((".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12", ".pfx")):
        return True

    return False


def _safe_path(relative_path: str) -> Path | None:
    """
    Validate a relative path without following symbolic links.

    Returns the validated path or None.
    """
    _validate_repository()

    requested = Path(relative_path)

    if requested.is_absolute():
        return None

    if ".." in requested.parts:
        return None

    current = REPOSITORY_ROOT

    try:
        for part in requested.parts:
            if part in ("", "."):
                continue

            if part in EXCLUDED_DIRECTORIES or _is_excluded_name(part):
                return None

            current = current / part

            # Check the original path component before resolving it.
            if current.is_symlink():
                return None

            if not current.exists():
                return None

        resolved = current.resolve(strict=True)
        resolved.relative_to(REPOSITORY_ROOT)

        return resolved

    except (OSError, ValueError, RuntimeError):
        return None


def _is_allowed_file(path: Path) -> bool:
    """Check whether a file meets the inspection policy."""
    if path.is_symlink() or not path.is_file():
        return False

    if _is_excluded_name(path.name):
        return False

    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return False

    try:
        if path.stat().st_size > MAX_FILE_SIZE:
            return False
    except OSError:
        return False

    return True


def _redact_secrets(content: str) -> str:
    """Apply best-effort redaction to common secret patterns."""
    for pattern, replacement in SECRET_PATTERNS:
        content = pattern.sub(replacement, content)

    return content


def get_project_structure() -> dict[str, Any]:
    """Return the permitted directory and file structure of the PHP repository."""
    _validate_repository()

    results = []

    for root, directories, files in os.walk(
        REPOSITORY_ROOT,
        followlinks=False,
    ):
        root_path = Path(root)

        # Do not traverse excluded or symbolic-link directories.
        directories[:] = sorted(
            directory
            for directory in directories
            if directory not in EXCLUDED_DIRECTORIES
            and not _is_excluded_name(directory)
            and not (root_path / directory).is_symlink()
        )

        for directory in directories:
            relative = (root_path / directory).relative_to(
                REPOSITORY_ROOT
            )
            results.append(f"{relative}/")

        for filename in sorted(files):
            path = root_path / filename

            if path.is_symlink():
                continue

            if _is_allowed_file(path):
                results.append(
                    str(path.relative_to(REPOSITORY_ROOT))
                )

            if len(results) >= MAX_RESULTS:
                return {
                    "repository": REPOSITORY_ROOT.name,
                    "entries": results[:MAX_RESULTS],
                    "truncated": True,
                }

    return {
        "repository": REPOSITORY_ROOT.name,
        "entries": results,
        "truncated": False,
    }


def list_files(directory: str = ".") -> dict[str, Any]:
    """List permitted files and directories inside a repository directory."""
    target = _safe_path(directory)

    if target is None or not target.is_dir():
        return {"error": "Directory is unavailable or not permitted."}

    results = []

    try:
        for path in sorted(target.iterdir()):
            if path.is_symlink():
                continue

            if path.name in EXCLUDED_DIRECTORIES:
                continue

            if _is_excluded_name(path.name):
                continue

            if path.is_dir():
                results.append({
                    "name": path.name,
                    "type": "directory",
                })

            elif _is_allowed_file(path):
                results.append({
                    "name": path.name,
                    "type": "file",
                })

            if len(results) >= MAX_RESULTS:
                break

    except OSError:
        return {"error": "Unable to list this directory."}

    return {
        "directory": str(target.relative_to(REPOSITORY_ROOT)),
        "entries": results,
    }


def read_file(file_path: str) -> dict[str, Any]:
    """Read a permitted source or documentation file, with sensitive values redacted."""
    target = _safe_path(file_path)

    if target is None or not _is_allowed_file(target):
        return {
            "error": "File is unavailable or not permitted for inspection."
        }

    try:
        content = target.read_text(
            encoding="utf-8",
            errors="strict",
        )

        content = _redact_secrets(content)

    except (OSError, UnicodeError):
        return {"error": "Unable to read this file."}

    return {
        "file": str(target.relative_to(REPOSITORY_ROOT)),
        "content": content,
    }
