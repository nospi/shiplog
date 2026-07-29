"""Command-line interface for shiplog."""

import subprocess
import sys
from pathlib import Path
from typing import Optional

import click

from .analysers.commits import CommitAnalyser
from .analysers.metrics import MetricsCalculator
from .analysers.techstack import TechStackAnalyser
from .extractors.git import GitExtractor
from .generators.markdown import MarkdownGenerator
from .models import ResumeData


@click.command()
@click.argument("repo_path", type=click.Path(exists=True, file_okay=False))
@click.option(
    "--branch",
    "-b",
    multiple=True,
    help="Branch(es) to analyse (default: current branch)",
)
@click.option(
    "--author",
    "-a",
    help="Filter commits by author name/email pattern",
)
@click.option(
    "--since",
    help="Analyse commits since date (YYYY-MM-DD)",
)
@click.option(
    "--until",
    help="Analyse commits until date (YYYY-MM-DD)",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    default="resume-extract.md",
    help="Output file (default: resume-extract.md)",
)
@click.option(
    "--stdout",
    is_flag=True,
    help="Print to stdout instead of file",
)
def main(
    repo_path: str,
    branch: tuple[str, ...],
    author: Optional[str],
    since: Optional[str],
    until: Optional[str],
    output: str,
    stdout: bool,
) -> None:
    """Extract career accomplishments from REPO_PATH.

    Analyses git history, detects tech stack, and generates markdown
    resume sections with quantified achievements.

    Example:

        shiplog ~/Projects/my-app -b main -a "John" -o resume.md
    """
    repo = Path(repo_path).resolve()
    branches = list(branch) if branch else None

    click.echo(f"Scanning repository: {repo}")
    if branches:
        click.echo(f"Branches: {', '.join(branches)}")
    if author:
        click.echo(f"Author filter: {author}")

    try:
        # Extract git data
        click.echo("\nExtracting git history...")
        git_extractor = GitExtractor(repo)

        commits = git_extractor.get_commits(
            branches=branches,
            author=author,
            since=since,
            until=until,
        )
        click.echo(f"  Found {len(commits)} commits")

        # Get file extensions and project files for tech stack detection.
        # Commits span every requested branch, but the file tree can only be
        # read from one — the first branch given, or HEAD.
        click.echo("\nDetecting tech stack...")
        if branches and len(branches) > 1:
            click.echo(f"  (tech stack read from '{branches[0]}' only)")
        file_extensions = git_extractor.get_file_extensions(branches)
        project_files = git_extractor.get_project_files(
            branches[0] if branches else "HEAD"
        )
        click.echo(f"  Found {len(file_extensions)} file types")
        click.echo(f"  Found {len(project_files)} project config files")

        # Analyse commits
        click.echo("\nAnalysing commits...")
        commit_analyser = CommitAnalyser()
        commit_analysis = commit_analyser.analyse(commits)
        click.echo(f"  Commit types: {dict(commit_analysis.by_type)}")
        click.echo(f"  Ticket refs: {len(commit_analysis.tickets_referenced)}")

        # Analyse tech stack
        techstack_analyser = TechStackAnalyser()
        tech_stack = techstack_analyser.analyse(file_extensions, project_files)
        click.echo(f"  Languages: {list(tech_stack.languages.keys())}")
        click.echo(f"  Frameworks: {tech_stack.frameworks}")

        # Calculate metrics
        click.echo("\nCalculating metrics...")
        metrics_calc = MetricsCalculator()
        metrics = metrics_calc.calculate(commits, commit_analysis)

        problem_domains = commit_analyser.infer_problem_domains(commit_analysis)

        # Build resume data
        resume_data = ResumeData(
            repo_name=git_extractor.get_repo_name(),
            branches=branches or ["HEAD"],
            tech_stack=tech_stack,
            commit_analysis=commit_analysis,
            metrics=metrics,
            problem_domains=problem_domains,
        )

        # Generate markdown
        click.echo("\nGenerating markdown...")
        generator = MarkdownGenerator()
        markdown = generator.generate(resume_data)

        # Output
        if stdout:
            click.echo("\n" + "=" * 60)
            click.echo(markdown)
        else:
            output_path = Path(output)
            output_path.write_text(markdown)
            click.echo(f"\nResume extract written to: {output_path.resolve()}")

    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        # git's own stderr says far more than the exit code does — an unknown
        # branch name, a corrupt repo, a bad date format.
        detail = (e.stderr or "").strip() or f"git exited with status {e.returncode}"
        click.echo(f"Error: {detail}", err=True)
        sys.exit(1)
    except OSError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
