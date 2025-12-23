"""Commit analysis for resume metrics."""

from collections import defaultdict
from datetime import datetime
from typing import Optional

from ..models import Commit, CommitAnalysis


class CommitAnalyser:
    """Aggregate commit data into resume-ready metrics."""

    def analyse(self, commits: list[Commit]) -> CommitAnalysis:
        """Aggregate commit data into analysis summary.

        Args:
            commits: List of Commit objects to analyse

        Returns:
            CommitAnalysis with aggregated data
        """
        if not commits:
            return CommitAnalysis()

        by_type: dict[str, int] = defaultdict(int)
        by_scope: dict[str, int] = defaultdict(int)
        tickets: set[str] = set()
        files_touched: dict[str, int] = defaultdict(int)
        total_insertions = 0
        total_deletions = 0
        merge_count = 0

        earliest: Optional[datetime] = None
        latest: Optional[datetime] = None

        for commit in commits:
            # Count by type
            if commit.commit_type:
                by_type[commit.commit_type] += 1

            # Count by scope
            if commit.scope:
                by_scope[commit.scope] += 1

            # Collect ticket references
            tickets.update(commit.ticket_refs)

            # Track file changes
            for filepath in commit.files_changed:
                files_touched[filepath] += 1

            # Sum line changes
            total_insertions += commit.insertions
            total_deletions += commit.deletions

            # Count merges
            if commit.is_merge:
                merge_count += 1

            # Track date range
            if earliest is None or commit.date < earliest:
                earliest = commit.date
            if latest is None or commit.date > latest:
                latest = commit.date

        return CommitAnalysis(
            total_commits=len(commits),
            by_type=dict(by_type),
            by_scope=dict(by_scope),
            tickets_referenced=tickets,
            files_touched=dict(files_touched),
            date_range=(earliest, latest),
            total_insertions=total_insertions,
            total_deletions=total_deletions,
            merge_count=merge_count,
        )

    def infer_problem_domains(
        self,
        analysis: CommitAnalysis,
        jira_issues: Optional[dict] = None,
    ) -> list[str]:
        """Infer problem domains from commit scopes and issue context.

        Args:
            analysis: CommitAnalysis with scope data
            jira_issues: Optional dict of issue key -> issue data

        Returns:
            List of inferred problem domains
        """
        domains: set[str] = set()

        # Map scopes to domains
        scope_domain_map = {
            "sync": "Data Synchronisation",
            "offline": "Offline-First Architecture",
            "api": "API Integration",
            "rest": "REST API Development",
            "auth": "Authentication & Security",
            "security": "Authentication & Security",
            "db": "Database Management",
            "database": "Database Management",
            "ui": "User Interface Development",
            "ux": "User Experience",
            "mobile": "Mobile Application Development",
            "ios": "iOS Development",
            "android": "Android Development",
            "test": "Testing & Quality Assurance",
            "tests": "Testing & Quality Assurance",
            "ci": "CI/CD Pipeline",
            "pipeline": "CI/CD Pipeline",
            "docs": "Technical Documentation",
            "perf": "Performance Optimisation",
            "cache": "Caching Strategies",
            "queue": "Message Queuing",
            "encryption": "Data Encryption",
        }

        for scope in analysis.by_scope.keys():
            scope_lower = scope.lower()
            for key, domain in scope_domain_map.items():
                if key in scope_lower:
                    domains.add(domain)

        # Infer from file paths
        for filepath in analysis.files_touched.keys():
            path_lower = filepath.lower()
            if "test" in path_lower:
                domains.add("Testing & Quality Assurance")
            if "api" in path_lower:
                domains.add("API Development")
            if "mobile" in path_lower or "maui" in path_lower or "xamarin" in path_lower:
                domains.add("Mobile Application Development")
            if "sync" in path_lower:
                domains.add("Data Synchronisation")

        # Add from Jira issues if available
        if jira_issues:
            for issue in jira_issues.values():
                issue_type = getattr(issue, "issue_type", "").lower()
                if "bug" in issue_type:
                    domains.add("Bug Resolution & Maintenance")
                if "feature" in issue_type or "story" in issue_type:
                    domains.add("Feature Development")

        return sorted(domains)
