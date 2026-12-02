"""Tests for bin/pre-pr-review against throwaway git repos."""
import json
import os
import subprocess
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parent.parent / "bin" / "pre-pr-review"


def sh(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, check=True).stdout


def run(cwd, *args):
    return subprocess.run([str(BIN), *args], cwd=cwd, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    sh(r, "git", "init", "-q", "-b", "main")
    (r / "keep.py").write_text("a\n")
    (r / "gone.py").write_text("x\n")
    (r / "old.txt").write_text("one two three four five six\n")
    sh(r, "git", "add", ".")
    sh(r, "git", "commit", "-qm", "base")
    sh(r, "git", "switch", "-qc", "feat")
    (r / "keep.py").write_text("a\nb\n")
    (r / "gone.py").unlink()
    sh(r, "git", "mv", "old.txt", "new.txt")
    (r / "added.py").write_text("y\n")
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-qm", "feat")
    (r / "untracked.md").write_text("u\n")
    return r


def test_info_lists_changes(repo):
    p = run(repo, "info", "main")
    assert p.returncode == 0, p.stderr
    i = json.loads(p.stdout)
    paths = {c["path"]: c["status"] for c in i["changed"]}
    assert paths == {"keep.py": "modified", "added.py": "added", "new.txt": "renamed",
                     "untracked.md": "untracked"}
    assert sorted(i["deleted"]) == ["gone.py", "old.txt"]
    assert i["uncommitted"] is True
    assert i["description"].endswith(os.path.join(".git", "pre-pr-review", "description.md"))


def test_crit_args_is_git_mode(repo):
    # No file arguments: crit shows diffs only in its git mode.
    assert run(repo, "crit-args", "main").stdout.splitlines() == ["--base-branch", "main"]


def write_desc(repo, text):
    run(repo, "init", "main")
    (repo / ".git" / "pre-pr-review" / "description.md").write_text(text)


def test_stage_and_unstage(repo):
    write_desc(repo, "# Title\n\n![plan](assets/plan.png)\n")
    p = run(repo, "stage", "main")
    assert p.returncode == 0, p.stderr
    staged = repo / "PR-DESCRIPTION.md"
    text = staged.read_text()
    assert text.startswith("# Title\n"), "line numbers must match the draft"
    assert "](.git/pre-pr-review/assets/plan.png)" in text
    # the staged copy is not part of the change request
    i = json.loads(run(repo, "info", "main").stdout)
    assert "PR-DESCRIPTION.md" not in {c["path"] for c in i["changed"]}
    assert run(repo, "unstage").returncode == 0
    assert not staged.exists()
    assert run(repo, "unstage").returncode == 0, "unstage with nothing staged is fine"


def test_info_clean_tree_ignores_staged_copy(repo):
    (repo / "untracked.md").unlink()
    write_desc(repo, "# T\n")
    run(repo, "stage", "main")
    assert json.loads(run(repo, "info", "main").stdout)["uncommitted"] is False


def test_stage_refuses_foreign_file(repo):
    write_desc(repo, "# T\n")
    (repo / "PR-DESCRIPTION.md").write_text("someone else's\n")
    assert run(repo, "stage", "main").returncode == 3
    assert run(repo, "unstage").returncode == 3
    assert (repo / "PR-DESCRIPTION.md").read_text() == "someone else's\n"


def test_stage_refuses_ignored(repo):
    write_desc(repo, "# T\n")
    (repo / ".git" / "info" / "exclude").write_text("PR-DESCRIPTION.md\n")
    assert run(repo, "stage", "main").returncode == 3


def test_stage_needs_description(repo):
    assert run(repo, "stage", "main").returncode == 3


def test_init_copies_single_template(repo):
    (repo / ".github").mkdir()
    (repo / ".github" / "pull_request_template.md").write_text("## Why\n")
    p = run(repo, "init", "main")
    assert p.returncode == 0, p.stderr
    desc = repo / ".git" / "pre-pr-review" / "description.md"
    assert desc.read_text() == "## Why\n"
    assert (repo / ".git" / "pre-pr-review" / "assets").is_dir()
    desc.write_text("edited\n")
    run(repo, "init", "main")
    assert desc.read_text() == "edited\n", "init must not overwrite an existing draft"


def test_runs_from_a_subfolder(repo):
    (repo / "sub").mkdir()
    paths = {c["path"] for c in json.loads(run(repo / "sub", "info", "main").stdout)["changed"]}
    assert "keep.py" in paths


def test_bad_base_exits_2(repo):
    assert run(repo, "info", "nosuchbase").returncode == 2


def test_unknown_command_exits_2(repo):
    assert run(repo, "frobnicate").returncode == 2
