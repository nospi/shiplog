"""Resume markdown output generation."""

from datetime import datetime
from typing import Optional

from ..models import (
    CommitAnalysis,
    DeliveryMetrics,
    JiraIssue,
    ResumeData,
    TechStack,
)


class MarkdownGenerator:
    """Generate markdown resume sections from extracted data."""

    def generate(self, data: ResumeData) -> str:
        """Generate complete resume markdown from extracted data.

        Args:
            data: ResumeData with all extracted information

        Returns:
            Formatted markdown string
        """
        lines: list[str] = []

        # Header
        lines.extend(self._header(data))

        # Technical Skills
        lines.extend(self._skills_section(data.tech_stack))

        # Delivery Achievements
        lines.extend(self._achievements_section(data.metrics, data.commit_analysis))

        # Problem Domains
        from ..analysers.commits import CommitAnalyser

        analyser = CommitAnalyser()
        domains = analyser.infer_problem_domains(data.commit_analysis, data.jira_issues)
        lines.extend(self._domains_section(domains))

        # Commit activity breakdown
        lines.extend(self._commit_breakdown(data.commit_analysis))

        # Notable work items from Jira
        if data.jira_issues:
            lines.extend(self._work_items_section(data.jira_issues))

        return "\n".join(lines)

    def _header(self, data: ResumeData) -> list[str]:
        """Generate document header."""
        lines = [
            f"# Resume Extract: {data.repo_name}",
            "",
            f"*Generated: {datetime.now().strftime('%Y-%m-%d')}*",
            f"*Branches analysed: {', '.join(data.branches)}*",
        ]

        # Date range
        start, end = data.commit_analysis.date_range
        if start and end:
            lines.append(
                f"*Period: {start.strftime('%Y-%m-%d')} to {end.strftime('%Y-%m-%d')}*"
            )

        lines.extend(["", "---", ""])
        return lines

    def _skills_section(self, tech_stack: TechStack) -> list[str]:
        """Generate technical skills section."""
        lines = ["## Technical Skills Demonstrated", ""]

        # Languages
        if tech_stack.languages:
            lines.append("### Languages")
            lang_list = ", ".join(f"**{lang}**" for lang in tech_stack.languages.keys())
            lines.extend([lang_list, ""])

        # Frameworks
        if tech_stack.frameworks:
            lines.append("### Frameworks & Libraries")
            lines.extend([", ".join(tech_stack.frameworks), ""])

        # Tools
        if tech_stack.tools:
            lines.append("### Tools & Practices")
            lines.extend([", ".join(tech_stack.tools), ""])

        # Patterns
        if tech_stack.patterns:
            lines.append("### Architectural Patterns")
            lines.extend([", ".join(tech_stack.patterns), ""])

        lines.append("---")
        lines.append("")
        return lines

    def _achievements_section(
        self, metrics: DeliveryMetrics, analysis: CommitAnalysis
    ) -> list[str]:
        """Generate delivery achievements section."""
        lines = ["## Delivery Achievements", ""]

        # Bullet points
        bullets = metrics.to_bullets()
        for bullet in bullets:
            lines.append(f"- {bullet}")

        # Add ticket count if significant
        if analysis.tickets_referenced:
            lines.append(
                f"- Addressed {len(analysis.tickets_referenced)} tracked issues"
            )

        lines.extend(["", "---", ""])
        return lines

    def _domains_section(self, domains: list[str]) -> list[str]:
        """Generate problem domains section."""
        if not domains:
            return []

        lines = ["## Problem Domains", ""]
        for domain in domains:
            lines.append(f"- {domain}")

        lines.extend(["", "---", ""])
        return lines

    def _commit_breakdown(self, analysis: CommitAnalysis) -> list[str]:
        """Generate commit activity breakdown table."""
        if not analysis.by_type:
            return []

        lines = [
            "## Commit Activity",
            "",
            f"**Total commits:** {analysis.total_commits}",
            "",
            "| Type | Count | Description |",
            "|------|-------|-------------|",
        ]

        type_descriptions = {
            "feat": "New features",
            "fix": "Bug fixes",
            "refactor": "Code improvements",
            "chore": "Maintenance tasks",
            "docs": "Documentation",
            "test": "Testing",
            "style": "Code style",
            "perf": "Performance",
            "ci": "CI/CD",
            "build": "Build system",
            "revert": "Reverts",
        }

        for commit_type, count in sorted(
            analysis.by_type.items(), key=lambda x: -x[1]
        ):
            desc = type_descriptions.get(commit_type, "Other")
            lines.append(f"| {commit_type} | {count} | {desc} |")

        lines.extend(["", "---", ""])
        return lines

    def _work_items_section(self, jira_issues: dict[str, JiraIssue]) -> list[str]:
        """Generate notable work items section from Jira issues."""
        lines = ["## Notable Work Items", ""]

        for key, issue in sorted(jira_issues.items()):
            lines.append(f"### {key}: {issue.summary}")
            lines.append(f"*Type: {issue.issue_type} | Status: {issue.status}*")
            lines.append("")
            if issue.description:
                # Truncate long descriptions
                desc = issue.description
                if len(desc) > 300:
                    desc = desc[:297] + "..."
                lines.append(desc)
                lines.append("")

        return lines
