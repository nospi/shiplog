"""Tests for git log parsing and delivery metrics."""

import subprocess

import pytest

from shiplog.extractors.git import FIELD_SEP, RECORD_SEP, GitExtractor
from shiplog.models import DeliveryMetrics


def _header(hash_val, parents, subject, name="Ada", email="ada@example.com"):
    fields = [hash_val, parents, name, email, "2025-01-01T09:00:00+11:00", subject]
    return RECORD_SEP + FIELD_SEP.join(fields)


def _parser():
    """A GitExtractor for parse-only tests, bypassing the repo check."""
    return GitExtractor.__new__(GitExtractor)


def test_stats_attach_to_their_own_commit():
    """Regression: git puts a blank line between header and numstat block.

    Treating that blank line as a record boundary shifted every commit's
    stats onto its neighbour and silently dropped the oldest commit's.
    """
    output = "\n".join(
        [
            _header("a" * 40, "b" * 40, "chore: Add MIT license"),
            "",
            "21\t0\tLICENSE",
            "",
            _header("b" * 40, "c" * 40, "feat: Add README"),
            "",
            "94\t0\tREADME.md",
            "",
            _header("c" * 40, "", "feat: Initial CLI"),
            "",
            "19\t0\tpyproject.toml",
            "147\t3\tshiplog/cli.py",
            "",
        ]
    )

    commits = _parser()._parse_log_output(output)

    assert [c.insertions for c in commits] == [21, 94, 166]
    assert [c.deletions for c in commits] == [0, 0, 3]
    assert [len(c.files_changed) for c in commits] == [1, 1, 2]
    # The root commit is the one the old parser dropped entirely.
    assert commits[-1].files_changed == ["pyproject.toml", "shiplog/cli.py"]


def test_binary_files_and_merge_parents():
    output = "\n".join(
        [
            _header("a" * 40, f"{'b' * 40} {'c' * 40}", "Merge branch 'feature'"),
            "",
            _header("b" * 40, "d" * 40, "feat(ui): Add logo, closes ABC-12 and DEF-345"),
            "",
            "-\t-\tassets/logo.png",
            "8\t2\tsrc/app.ts",
            "",
        ]
    )

    merge, feature = _parser()._parse_log_output(output)

    assert merge.is_merge is True
    assert feature.is_merge is False
    # Binary files count as files touched but contribute no line counts.
    assert feature.files_changed == ["assets/logo.png", "src/app.ts"]
    assert (feature.insertions, feature.deletions) == (8, 2)
    assert feature.commit_type == "feat"
    assert feature.scope == "ui"
    assert feature.ticket_refs == ["ABC-12", "DEF-345"]


def test_subject_mentioning_merge_is_not_a_merge():
    """Squash merges and prose alike: only parent count decides."""
    output = _header("a" * 40, "b" * 40, "Merge tooling added to the build") + "\n"

    (commit,) = _parser()._parse_log_output(output)

    assert commit.is_merge is False
    assert commit.commit_type is None


def test_separators_in_author_and_subject_do_not_split_fields():
    output = _header(
        "a" * 40, "b" * 40, "fix: handle a|b input", name="O'Neill | Contractor"
    )

    (commit,) = _parser()._parse_log_output(output)

    assert commit.author_name == "O'Neill | Contractor"
    assert commit.message == "fix: handle a|b input"


def test_bullets_reported_when_nothing_was_deleted():
    """Greenfield work has additions and no deletions — still worth stating."""
    metrics = DeliveryMetrics(lines_added=1200, lines_removed=0, files_modified=14)

    assert "Net 1,200 lines of code added across 14 files" in metrics.to_bullets()


def test_extraction_against_a_real_repo(tmp_path):
    """Guards the log format string and the parser against drifting apart."""
    run = lambda *a: subprocess.run(  # noqa: E731
        ["git", "-C", str(tmp_path), *a], check=True, capture_output=True
    )
    run("init", "-q", "-b", "main")
    run("config", "user.name", "Ada")
    run("config", "user.email", "ada@example.com")

    (tmp_path / "a.py").write_text("x = 1\ny = 2\n")
    run("add", "-A")
    run("commit", "-qm", "feat(core): first ABC-1")

    (tmp_path / "b.py").write_text("z = 3\n")
    (tmp_path / "a.py").write_text("x = 1\n")
    run("add", "-A")
    run("commit", "-qm", "fix: second")

    commits = GitExtractor(tmp_path).get_commits()

    assert [c.message for c in commits] == ["fix: second", "feat(core): first ABC-1"]
    newest, oldest = commits
    assert (oldest.insertions, oldest.deletions) == (2, 0)
    assert oldest.files_changed == ["a.py"]
    assert oldest.commit_type == "feat" and oldest.ticket_refs == ["ABC-1"]
    # One line added in b.py, one removed from a.py.
    assert (newest.insertions, newest.deletions) == (1, 1)
    assert sorted(newest.files_changed) == ["a.py", "b.py"]


def test_non_repo_path_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Not a git repository"):
        GitExtractor(tmp_path)
