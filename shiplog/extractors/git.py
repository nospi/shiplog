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


class GitExtractor:
    """Extract commit data from a git repository."""

    def __init__(self, repo_path: Path):
        self.repo_path = Path(repo_path).resolve()
        if not (self.repo_path / ".git").exists():
            raise ValueError(f"Not a git repository: {repo_path}")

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
        # Build git log command
        # Format: hash|author_name|author_email|date|subject
        log_format = "%H|%an|%ae|%aI|%s"
        cmd = ["log", f"--format={log_format}", "--numstat"]

        if branches:
            cmd.extend(branches)

        if author:
            cmd.append(f"--author={author}")

        if since:
            cmd.append(f"--since={since}")

        if until:
            cmd.append(f"--until={until}")

        output = self._run_git(*cmd)
        return self._parse_log_output(output)

    def _parse_log_output(self, output: str) -> list[Commit]:
        """Parse git log --numstat output into Commit objects."""
        commits = []
        current_commit = None
        files_changed = []
        insertions = 0
        deletions = 0

        for line in output.split("\n"):
            line = line.strip()

            if not line:
                # Empty line - end of file stats for current commit
                if current_commit:
                    current_commit.files_changed = files_changed
                    current_commit.insertions = insertions
                    current_commit.deletions = deletions
                    commits.append(current_commit)
                    current_commit = None
                    files_changed = []
                    insertions = 0
                    deletions = 0
                continue

            # Check if this is a commit line (hash|author|email|date|subject)
            parts = line.split("|", 4)
            if len(parts) == 5 and len(parts[0]) == 40:
                # Save previous commit if exists
                if current_commit:
                    current_commit.files_changed = files_changed
                    current_commit.insertions = insertions
                    current_commit.deletions = deletions
                    commits.append(current_commit)
                    files_changed = []
                    insertions = 0
                    deletions = 0

                hash_val, author_name, author_email, date_str, message = parts

                # Fix Z suffix for Python 3.10 compatibility
                if date_str.endswith("Z"):
                    date_str = date_str[:-1] + "+00:00"

                # Parse conventional commit
                commit_type, scope, description = self._parse_conventional_commit(message)

                # Extract ticket references
                ticket_refs = TICKET_REF_RE.findall(message)

                # Check if merge commit
                is_merge = message.lower().startswith("merge ")

                current_commit = Commit(
                    hash=hash_val,
                    author_name=author_name,
                    author_email=author_email,
                    date=datetime.fromisoformat(date_str),
                    message=message,
                    commit_type=commit_type,
                    scope=scope,
                    description=description or message,
                    ticket_refs=ticket_refs,
                    is_merge=is_merge,
                )
            else:
                # This should be numstat line: insertions deletions filename
                stat_parts = line.split("\t")
                if len(stat_parts) == 3:
                    ins, dels, filename = stat_parts
                    files_changed.append(filename)
                    try:
                        insertions += int(ins) if ins != "-" else 0
                        deletions += int(dels) if dels != "-" else 0
                    except ValueError:
                        pass  # Binary files show "-" for stats

        # Don't forget the last commit
        if current_commit:
            current_commit.files_changed = files_changed
            current_commit.insertions = insertions
            current_commit.deletions = deletions
            commits.append(current_commit)

        return commits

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
            branches: Branches to check (uses first one, or current)

        Returns:
            Dict mapping extension to count
        """
        # Get file list from the specified branch
        branch = branches[0] if branches else "HEAD"

        try:
            output = self._run_git("ls-tree", "-r", "--name-only", branch)
        except subprocess.CalledProcessError:
            return {}

        extensions: dict[str, int] = {}
        for line in output.strip().split("\n"):
            if not line:
                continue
            path = Path(line)
            ext = path.suffix.lower()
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
                if pattern.startswith("*"):
                    if filename.endswith(pattern[1:]):
                        try:
                            content = self._run_git("show", f"{branch}:{line}")
                            project_files[line] = content
                        except subprocess.CalledProcessError:
                            pass
                elif filename == pattern:
                    try:
                        content = self._run_git("show", f"{branch}:{line}")
                        project_files[line] = content
                    except subprocess.CalledProcessError:
                        pass

        return project_files

    def get_merge_count(
        self,
        branches: Optional[list[str]] = None,
        author: Optional[str] = None,
    ) -> int:
        """Count merge commits (proxy for PR count)."""
        cmd = ["log", "--merges", "--oneline"]

        if branches:
            cmd.extend(branches)

        if author:
            cmd.append(f"--author={author}")

        output = self._run_git(*cmd)
        return len([line for line in output.strip().split("\n") if line])

    def get_repo_name(self) -> str:
        """Get the repository name from the path."""
        return self.repo_path.name
