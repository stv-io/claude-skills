import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

P = pathlib.Path(__file__).resolve().parent.parent / "bin" / "prove-it"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=ENV)


def pi(repo, *args, ok=True, stdin=None):
    r = subprocess.run([sys.executable, str(P), *map(str, args)], cwd=repo, capture_output=True,
                       text=True, input=stdin, env=ENV)
    if ok:
        assert r.returncode == 0, r.stdout + r.stderr
    return r


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "main")
    (r / "t.sh").write_text("echo old\n")
    git(r, "add", ".")
    git(r, "commit", "-qm", "base")
    git(r, "switch", "-qc", "feat")
    (r / "t.sh").write_text("echo new\n")
    git(r, "commit", "-qam", "change")
    return r


def run_json(repo):
    root = repo / ".git" / "prove-it"
    return json.loads((root / (root / "latest").read_text().strip() / "run.json").read_text())


def test_start_makes_base_worktree(repo):
    out = pi(repo, "start", "main").stdout
    r = run_json(repo)
    wt = pathlib.Path(r["base_worktree"])
    assert (wt / "t.sh").read_text() == "echo old\n"
    assert r["branch"] == "feat" and not r["uncommitted"] and "base worktree" in out
    pi(repo, "finish")
    assert not wt.exists()


def test_start_refuses_when_there_is_no_change(repo):
    git(repo, "switch", "-q", "main")
    assert "no change to prove" in pi(repo, "start", "main", ok=False).stderr


def test_start_notes_uncommitted_edits(repo):
    (repo / "t.sh").write_text("echo newer\n")
    pi(repo, "start", "main")
    assert run_json(repo)["uncommitted"]
    pi(repo, "finish")


def test_record_rules(repo, tmp_path):
    pi(repo, "start", "main")
    assert pi(repo, "claim", "prints new").stdout.strip() == "1"
    ev = tmp_path / "out.txt"
    ev.write_text("new\n")
    assert "same answer" in pi(repo, "record", 1, "--result", "proven", "--base", "x", "--change", "x",
                               "--evidence", ev, ok=False).stderr
    assert "--evidence" in pi(repo, "record", 1, "--result", "proven", "--base", "old", "--change", "new",
                              ok=False).stderr
    assert "--why" in pi(repo, "record", 1, "--result", "not-proven", ok=False).stderr
    pi(repo, "record", 1, "--result", "proven", "--base", "old", "--change", "new", "--evidence", ev)
    c = run_json(repo)["claims"][0]
    assert c["result"] == "proven" and c["evidence"] == ["evidence/out.txt"]
    pi(repo, "finish")


def test_report_orders_failures_first_and_demands_not_covered(repo, tmp_path):
    pi(repo, "start", "main")
    ev = tmp_path / "e.txt"
    ev.write_text("x")
    pi(repo, "claim", "good")
    pi(repo, "claim", "bad")
    pi(repo, "claim", "open")
    pi(repo, "record", 1, "--result", "proven", "--base", "a", "--change", "b", "--evidence", ev)
    pi(repo, "record", 2, "--result", "failed", "--base", "a", "--change", "a")
    r = pi(repo, "report", ok=False)
    assert r.returncode == 1 and "claims 3 have no result" in r.stderr and "Not covered" in r.stderr
    rows = [line for line in r.stdout.splitlines() if line.startswith("| ") and line[2].isdigit()]
    assert [row.split("|")[1].strip() for row in rows] == ["3", "2", "1"]
    pi(repo, "record", 3, "--result", "not-proven", "--why", "needs prod")
    pi(repo, "not-covered", "IAM at apply time")
    r = pi(repo, "report")
    assert "1 proven, 1 failed, 1 not proven" in r.stdout
    pi(repo, "finish")


PLAN = {"resource_changes": [
    {"address": "aws_s3_bucket.logs", "change": {"actions": ["delete", "create"]}},
    {"address": "aws_iam_role.app", "change": {"actions": ["update"]}},
    {"address": "aws_vpc.main", "change": {"actions": ["no-op"]}},
    {"address": "aws_sqs_queue.old", "change": {"actions": ["delete"]}},
]}


def test_tf_actions_and_compare(tmp_path):
    r = pi(tmp_path, "tf-actions", "-", stdin=json.dumps(PLAN))
    assert r.stdout.splitlines() == ["delete aws_sqs_queue.old", "replace aws_s3_bucket.logs",
                                     "update aws_iam_role.app"]
    assert "1 delete, 1 replace, 1 update" in r.stderr
    (tmp_path / "change.txt").write_text(r.stdout)
    (tmp_path / "base.txt").write_text("update aws_iam_role.app\nupdate aws_vpc.flow\n")
    out = pi(tmp_path, "tf-compare", "base.txt", "change.txt").stdout
    assert "+ delete aws_sqs_queue.old   <- delete" in out and "+ replace aws_s3_bucket.logs   <- delete" in out
    assert "- update aws_vpc.flow" in out
    assert "identical" in pi(tmp_path, "tf-compare", "base.txt", "base.txt").stdout


def test_tf_actions_refuses_binary_plan(tmp_path):
    assert "binary plan" in pi(tmp_path, "tf-actions", "plan.bin", ok=False).stderr


def test_finish_deletes_plan_files_in_run_and_lists_repo_ones(repo):
    pi(repo, "start", "main")
    root = repo / ".git" / "prove-it"
    d = root / (root / "latest").read_text().strip()
    (d / "evidence" / "plan.bin").write_text("secret")
    (repo / "tfplan").write_text("secret")
    out = pi(repo, "finish").stdout
    assert not (d / "evidence" / "plan.bin").exists() and "evidence/plan.bin" in out
    assert (repo / "tfplan").exists() and "not deleted" in out


def test_kind_up_refuses_without_kind(repo, tmp_path):
    pi(repo, "start", "main")
    git_dir = os.path.dirname(shutil.which("git"))
    r = subprocess.run([sys.executable, str(P), "kind", "up"], cwd=repo, capture_output=True, text=True,
                       env={**ENV, "PATH": git_dir if not shutil.which("kind", path=git_dir) else str(tmp_path)})
    assert r.returncode != 0 and "kind is not installed" in r.stderr
    pi(repo, "finish")
