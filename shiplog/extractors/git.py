"""Git repository data extraction."""

import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..models import Commit


# Conventional commit pattern
CONVENTIONAL_COMMIT_RE = re.compile(
    r"^(?P<type>feat|fix|refactor|chore|docs|test|style|perf|ci|build|revert)"
    r"(?:\((?P<scope>[^)]+)\))?"
    r"(?P<breaking>!)?"
    r":\s*"
    r"(?P<description>.+)$",
    re.IGNORECASE,
)

# Ticket reference pattern (e.g., SMA-123, CLZR-456)
TICKET_REF_RE = re.compile(r"\b([A-Z]{2,}-\d+)\b")

# NUL prefixes every commit header so header lines can never be confused with
# numstat lines or the blank line git emits between the two. Neither filenames
# nor numstat output can contain NUL. Unit separator splits the header fields:
# safe against "|" in author names and subjects, which would otherwise land in
# the wrong fields.
RECORD_SEP = "\x00"
FIELD_SEP = "\x1f"
# Git's own escapes for those bytes. The separators cannot be written literally
# here: argv strings are NUL-terminated, so a real NUL cannot survive exec.
HEADER_FIELDS = ("%H", "%P", "%an", "%ae", "%aI", "%s")
LOG_FORMAT = "%x00" + "%x1f".join(HEADER_FIELDS)


class GitExtractor:
    """Extract commit data from a git repository."""

    def __init__(self, repo_path: Path):
        self.repo_path = Path(repo_path).resolve()
        try:
            self._run_git("rev-parse", "--git-dir")
        except subprocess.CalledProcessError as e:
            raise ValueError(f"Not a git repository: {repo_path}") from e
        except FileNotFoundError as e:
            raise ValueError("git executable not found on PATH") from e

    def _run_git(self, *args: str) -> str:
        """Run a git command and return stdout."""
        result = subprocess.run(
            ["git", "-C", str(self.repo_path), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout

    def get_commits(
        self,
        branches: Optional[list[str]] = None,
        author: Optional[str] = None,
        since: Optional[str] = None,
        until: Optional[str] = None,
    ) -> list[Commit]:
        """Extract commits with conventional commit parsing.

        Args:
            branches: List of branches to analyse (default: current branch)
            author: Filter by author name/email pattern
            since: Start date (YYYY-MM-DD)
            until: End date (YYYY-MM-DD)

        Returns:
            List of parsed Commit objects
        """
        cmd = ["log", f"--format={LOG_FORMAT}", "--numstat"]

        if author:
            cmd.append(f"--author={author}")

        if since:
            cmd.append(f"--since={since}")

        if until:
            cmd.append(f"--until={until}")

        if branches:
            cmd.extend(branches)

        # Terminate revisions so a branch sharing a name with a file is never
        # read as a pathspec.
        cmd.append("--")

        output = self._run_git(*cmd)
        return self._parse_log_output(output)

    def _parse_log_output(self, output: str) -> list[Commit]:
        """Parse git log --numstat output into Commit objects.

        Git emits a blank line between each commit header and its numstat
        block, so headers are identified by the NUL record separator rather
        than by position.
        """
        commits: list[Commit] = []
        current: Optional[Commit] = None

        for line in output.split("\n"):
            if line.startswith(RECORD_SEP):
                current = self._parse_header(line[len(RECORD_SEP) :])
                if current:
                    commits.append(current)
                continue

            if current is None:
                continue

            # numstat line: insertions\tdeletions\tfilename
            stat_parts = line.rstrip("\r").split("\t")
            if len(stat_parts) != 3:
                continue
            ins, dels, filename = stat_parts
            current.files_changed.append(filename)
            # Binary files report "-" for both counts.
            current.insertions += int(ins) if ins.isdigit() else 0
            current.deletions += int(dels) if dels.isdigit() else 0

        return commits

    def _parse_header(self, header: str) -> Optional[Commit]:
        """Build a Commit from a log header line, or None if malformed."""
        parts = header.split(FIELD_SEP)
        if len(parts) != len(HEADER_FIELDS):
            return None

        hash_val, parents, author_name, author_email, date_str, message = parts

        # Fix Z suffix for Python 3.10 compatibility
        if date_str.endswith("Z"):
            date_str = date_str[:-1] + "+00:00"

        commit_type, scope, description = self._parse_conventional_commit(message)

        return Commit(
            hash=hash_val,
            author_name=author_name,
            author_email=author_email,
            date=datetime.fromisoformat(date_str),
            message=message,
            commit_type=commit_type,
            scope=scope,
            description=description or message,
            ticket_refs=TICKET_REF_RE.findall(message),
            # More than one parent means a merge; the subject text is not a
            # reliable signal (squash merges, subjects merely mentioning
            # "merge").
            is_merge=len(parents.split()) > 1,
        )

    def _parse_conventional_commit(
        self, message: str
    ) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """Parse a conventional commit message.

        Returns:
            Tuple of (type, scope, description) or (None, None, None) if not conventional
        """
        match = CONVENTIONAL_COMMIT_RE.match(message)
        if match:
            return (
                match.group("type").lower(),
                match.group("scope"),
                match.group("description"),
            )
        return None, None, None

    def get_file_extensions(self, branches: Optional[list[str]] = None) -> dict[str, int]:
        """Count files by extension for tech stack detection.

        Args:
            branches: Branches to check (uses the first one, or current)

        Returns:
            Dict mapping extension to count
        """
        branch = branches[0] if branches else "HEAD"

        try:
            output = self._run_git("ls-tree", "-r", "--name-only", branch)
        except subprocess.CalledProcessError:
            return {}

        extensions: dict[str, int] = {}
        for line in output.strip().split("\n"):
            if not line:
                continue
            ext = Path(line).suffix.lower()
            if ext:
                extensions[ext] = extensions.get(ext, 0) + 1

        return extensions

    def get_project_files(self, branch: str = "HEAD") -> dict[str, str]:
        """Find and read project config files.

        Returns:
            Dict mapping filename to content
        """
        project_file_patterns = [
            "*.csproj",
            "*.sln",
            "package.json",
            "go.mod",
            "Cargo.toml",
            "requirements.txt",
            "pyproject.toml",
        ]

        try:
            output = self._run_git("ls-tree", "-r", "--name-only", branch)
        except subprocess.CalledProcessError:
            return {}

        project_files = {}
        for line in output.strip().split("\n"):
            if not line:
                continue
            filename = Path(line).name
            for pattern in project_file_patterns:
                matches = (
                    filename.endswith(pattern[1:])
                    if pattern.startswith("*")
                    else filename == pattern
                )
                if not matches:
                    continue
                try:
                    project_files[line] = self._run_git("show", f"{branch}:{line}")
                except subprocess.CalledProcessError:
                    pass
                break

        return project_files

    def get_repo_name(self) -> str:
        """Get the repository name from the path."""
        return self.repo_path.name
