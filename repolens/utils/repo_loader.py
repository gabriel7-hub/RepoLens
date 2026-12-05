"""
Repository loader utility for RepoLens.

Provides utilities to fetch repositories from GitHub into temporary directories.
"""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

_CREDENTIAL_URL_ERROR = (
    "Credentials in repository URLs are not supported. Configure Git Credential "
    "Manager or another Git credential helper, then use a credential-free GitHub URL."
)
_INVALID_REPOSITORY_URL_ERROR = "Invalid GitHub repository URL."


def validate_repository_source(source: str) -> str | None:
    """Return a normalized GitHub clone URL, or ``None`` for a local path.

    URL-like inputs are validated here so malformed remote URLs cannot fall
    through to local-path analysis. URL user information is rejected before
    any caller can print the source or start a clone.

    Raises:
        ValueError: If a URL-like source is invalid or contains URL user
            information.
    """
    candidate = source
    if candidate.startswith(("github.com/", "www.github.com/")):
        candidate = "https://" + candidate

    is_windows_path = bool(re.match(r"^[A-Za-z]:", candidate))
    is_unc_path = candidate.startswith(("\\\\", "//")) and "://" not in candidate
    if candidate.startswith("//") and is_unc_path:
        try:
            network_host = urlparse("https:" + candidate).hostname
        except ValueError:
            network_host = None
        if network_host in ("github.com", "www.github.com"):
            raise ValueError(_INVALID_REPOSITORY_URL_ERROR) from None
    has_uri_scheme = bool(re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", candidate))
    looks_remote = (
        candidate.startswith(("http://", "https://"))
        or has_uri_scheme and not is_windows_path
        or bool(re.match(r"^[^/\\]+@[^/\\:]+:", candidate))
    )
    if is_unc_path or not looks_remote:
        return None

    try:
        parsed = urlparse(candidate)
        hostname = parsed.hostname
        # Accessing .port also validates malformed numeric ports.
        port = parsed.port
    except ValueError:
        raise ValueError(_INVALID_REPOSITORY_URL_ERROR) from None

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError(_CREDENTIAL_URL_ERROR)

    if (
        parsed.scheme.lower() not in ("http", "https")
        or hostname not in ("github.com", "www.github.com")
        or port is not None
    ):
        raise ValueError(_INVALID_REPOSITORY_URL_ERROR)

    path_parts = [part for part in parsed.path.split("/") if part]
    if len(path_parts) < 2 or path_parts[0] in (".", "..") or path_parts[1] in (".", ".."):
        raise ValueError(_INVALID_REPOSITORY_URL_ERROR)

    owner, repository = path_parts[:2]
    repository = repository.removesuffix(".git")
    if not owner or not repository:
        raise ValueError(_INVALID_REPOSITORY_URL_ERROR)
    return f"https://github.com/{owner}/{repository}.git"


def is_github_url(path: str) -> bool:
    """
    Check if a given string is a valid GitHub URL.

    Args:
        path: The path or URL to check.

    Returns:
        True for a supported GitHub URL, False for a local path.

    Raises:
        ValueError: If the input is URL-like but invalid or contains URL user
            information.
    """
    return validate_repository_source(path) is not None


def normalize_github_url(url: str) -> str:
    """
    Normalize a GitHub URL to the standard cloning format.
    
    Examples:
    - https://github.com/user/repo
    - https://github.com/user/repo.git
    - https://github.com/user/repo/tree/main

    All normalize to: https://github.com/user/repo.git
    
    Args:
        url: The GitHub URL to normalize.
        
    Returns:
        The normalized GitHub clone URL.
        
    Raises:
        ValueError: If the URL is invalid or contains URL user information.
    """
    normalized_url = validate_repository_source(url)
    if normalized_url is None:
        raise ValueError(_INVALID_REPOSITORY_URL_ERROR)
    return normalized_url


def clone_repo(url: str) -> Path:
    """
    Clone a GitHub repository into a temporary directory using shallow clone.
    
    Args:
        url: The GitHub URL to clone.
        
    Returns:
        The Path to the cloned repository directory.
        
    Raises:
        ValueError: If the URL is not a valid GitHub URL.
        RuntimeError: If the git clone command fails.
    """
    normalized_url = normalize_github_url(url)
    
    try:
        temp_dir = tempfile.mkdtemp(prefix="repolens_")
    except Exception as exc:
        raise RuntimeError(f"Failed to create temporary directory: {exc}") from exc
        
    if shutil.which("git") is None:
        cleanup_repo(Path(temp_dir))
        raise RuntimeError(
            "Git is not installed or not found in PATH. "
            "Please install Git to analyze GitHub repositories."
        )
    
    try:
        subprocess.run(
            ["git", "clone", "--depth=1", normalized_url, temp_dir],
            check=True,
            capture_output=True,
            text=True
        )
        return Path(temp_dir)
    except subprocess.CalledProcessError as exc:
        cleanup_repo(Path(temp_dir))
        stderr = exc.stderr or ""
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        lower_stderr = stderr.lower()
        
        if "authentication failed" in lower_stderr or "could not read username" in lower_stderr:
            message = _CREDENTIAL_URL_ERROR
        elif "not found" in lower_stderr:
            message = "Repository was not found or is private."
        elif "could not resolve host" in lower_stderr or "connection timed out" in lower_stderr or "network is unreachable" in lower_stderr:
            message = "Network failure while cloning the repository. Check your connection."
        else:
            message = "Git failed to clone the repository. Check the URL and Git configuration."
        raise RuntimeError(message) from None


def cleanup_repo(path: Path) -> None:
    """
    Clean up a cloned repository directory.
    
    Args:
        path: The Path to the directory to remove.
        
    Note:
        This function never raises an exception.
    """
    try:
        if path.exists() and path.is_dir():
            # Handle Windows permission issues with removing read-only git files
            def onerror(func, p, exc_info):
                import stat
                if not os.access(p, os.W_OK):
                    os.chmod(p, stat.S_IWUSR)
                    try:
                        func(p)
                    except Exception:
                        pass
                else:
                    pass
            shutil.rmtree(path, onerror=onerror)
    except Exception:
        pass
