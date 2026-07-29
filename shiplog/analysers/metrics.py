"""Delivery metrics calculation."""

from ..models import Commit, CommitAnalysis, DeliveryMetrics


class MetricsCalculator:
    """Calculate quantified delivery metrics from commit analysis."""

    def calculate(
        self,
        commits: list[Commit],
        analysis: CommitAnalysis,
    ) -> DeliveryMetrics:
        """Calculate delivery metrics from commits and analysis.

        Args:
            commits: List of Commit objects
            analysis: CommitAnalysis with aggregated data

        Returns:
            DeliveryMetrics with quantified achievements
        """
        # Count by commit type
        features = analysis.by_type.get("feat", 0)
        fixes = analysis.by_type.get("fix", 0)
        refactors = analysis.by_type.get("refactor", 0)

        # PRs approximated by merge commits
        prs = analysis.merge_count

        # Unique files modified
        files_modified = len(analysis.files_touched)

        return DeliveryMetrics(
            features_delivered=features,
            bugs_fixed=fixes,
            refactors_completed=refactors,
            prs_merged=prs,
            tickets_referenced=len(analysis.tickets_referenced),
            lines_added=analysis.total_insertions,
            lines_removed=analysis.total_deletions,
            files_modified=files_modified,
        )
