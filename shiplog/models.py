"""Data models for resume scanner."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Commit:
    """Represents a parsed git commit."""

    hash: str
    author_name: str
    author_email: str
    date: datetime
    message: str
    commit_type: Optional[str] = None  # feat, fix, refactor, etc.
    scope: Optional[str] = None        # (api), (ui), etc.
    description: str = ""              # The actual commit message after type:
    ticket_refs: list[str] = field(default_factory=list)
    files_changed: list[str] = field(default_factory=list)
    insertions: int = 0
    deletions: int = 0
    is_merge: bool = False


@dataclass
class TechStack:
    """Detected technology stack from a repository."""

    languages: dict[str, int] = field(default_factory=dict)      # {".cs": 45, ...}
    frameworks: list[str] = field(default_factory=list)          # ["MAUI", "SQLite"]
    tools: list[str] = field(default_factory=list)               # ["git", "dotnet"]
    patterns: list[str] = field(default_factory=list)            # ["MVVM", "DI"]


@dataclass
class CommitAnalysis:
    """Aggregated analysis of commits."""

    total_commits: int = 0
    by_type: dict[str, int] = field(default_factory=dict)        # {'feat': 45, ...}
    by_scope: dict[str, int] = field(default_factory=dict)       # {'api': 12, ...}
    tickets_referenced: set[str] = field(default_factory=set)
    files_touched: dict[str, int] = field(default_factory=dict)  # File change freq
    date_range: tuple[Optional[datetime], Optional[datetime]] = (None, None)
    total_insertions: int = 0
    total_deletions: int = 0
    merge_count: int = 0


@dataclass
class DeliveryMetrics:
    """Quantified delivery achievements."""

    features_delivered: int = 0
    bugs_fixed: int = 0
    refactors_completed: int = 0
    prs_merged: int = 0
    # Tickets named in commit messages. Referenced is not closed — do not
    # report these as completed work.
    tickets_referenced: int = 0
    lines_added: int = 0
    lines_removed: int = 0
    files_modified: int = 0

    def to_bullets(self) -> list[str]:
        """Generate achievement bullet points."""
        bullets = []
        if self.features_delivered:
            bullets.append(f"Delivered {self.features_delivered} new features")
        if self.bugs_fixed:
            bullets.append(f"Resolved {self.bugs_fixed} bugs improving system stability")
        if self.refactors_completed:
            bullets.append(f"Completed {self.refactors_completed} refactoring initiatives")
        if self.prs_merged:
            bullets.append(f"Merged {self.prs_merged} pull requests through code review")
        if self.lines_added or self.lines_removed:
            net = self.lines_added - self.lines_removed
            if net > 0:
                bullets.append(f"Net {net:,} lines of code added across {self.files_modified} files")
            elif net < 0:
                bullets.append(f"Reduced codebase by {abs(net):,} lines through cleanup and refactoring")
        return bullets


@dataclass
class JiraIssue:
    """Jira issue context."""

    key: str
    summary: str
    issue_type: str
    status: str
    description: Optional[str] = None
    labels: list[str] = field(default_factory=list)


@dataclass
class ResumeData:
    """Complete extracted resume data."""

    repo_name: str
    branches: list[str]
    tech_stack: TechStack
    commit_analysis: CommitAnalysis
    metrics: DeliveryMetrics
    problem_domains: list[str] = field(default_factory=list)
    jira_issues: dict[str, JiraIssue] = field(default_factory=dict)
