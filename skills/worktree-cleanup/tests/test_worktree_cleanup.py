"""worktree-cleanup against throwaway repos with a local bare remote: one test per verdict."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "bin" / "worktree-cleanup"


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Env:
    def __init__(self, tmp):
        self.tmp, self.root, self.out = tmp, tmp / "code", tmp / "out"
        self.repo = self.root / "app"
        self.repo.mkdir(parents=True)
        sh(tmp, "git", "init", "-q", "--bare", "-b", "main", "remote.git")
        sh(self.repo, "git", "init", "-q", "-b", "main")
        for k, v in (("user.email", "t@example.com"), ("user.name", "t"), ("commit.gpgsign", "false")):
            sh(self.repo, "git", "config", k, v)
        (self.repo / ".gitignore").write_text(".env\nnode_modules/\n*.tfstate\n.terragrunt-cache/\nnested/\n.terraform.lock.hcl\npublic/\n.claude/\n.context/\n")
        self.commit(self.repo, "base.txt", "base")
        sh(self.repo, "git", "remote", "add", "origin", str(tmp / "remote.git"))
        sh(self.repo, "git", "push", "-q", "-u", "origin", "main")
        sh(self.repo, "git", "remote", "set-head", "origin", "main")

    def commit(self, where, name, text):
        (where / name).write_text(text)
        sh(where, "git", "add", "-A")
        sh(where, "git", "commit", "-qm", name)

    def add(self, name, *args):
        sh(self.repo, "git", "worktree", "add", "-q", *(args or ("-b", name)), str(self.root / name))
        return self.root / name

    def age(self, days=30):
        t = time.time() - days * 86400
        for f in (self.repo / ".git" / "worktrees").rglob("*"):
            os.utime(f, (t, t))

    def run(self, *args):
        env = {**os.environ, "HOME": str(self.tmp)}
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], env=env, cwd=self.tmp,
                              capture_output=True, text=True)

    def scan(self, *args):
        r = self.run("scan", "--out", self.out, *args, self.root)
        assert r.returncode == 0, r.stderr
        return {Path(x["path"]).name: x for x in json.loads((self.out / "report.json").read_text())["rows"]}

    def remove(self, *args):
        return self.run("remove", "--out", self.out, *args)


@pytest.fixture
def e(tmp_path):
    return Env(tmp_path.resolve())


def test_merged_is_safe_and_remove_keeps_branch(e):
    wt = e.add("feat")
    e.age()
    assert e.scan()["feat"]["verdict"] == "safe"
    assert "WOULD REMOVE" in e.remove("--dry-run", wt).stdout and wt.exists()
    assert "REMOVED" in e.remove(wt).stdout
    assert not wt.exists() and "feat" in sh(e.repo, "git", "branch", "--list", "feat")
    restore = json.loads((e.out / "removed.jsonl").read_text())["restore"]
    sh(e.tmp, *restore)
    assert (wt / "base.txt").exists()


def test_squash_merge_detected_without_touching_the_object_store(e):
    wt = e.add("sq")
    e.commit(wt, "a.txt", "a")
    e.commit(wt, "b.txt", "b")
    sh(e.repo, "git", "merge", "-q", "--squash", "sq")
    sh(e.repo, "git", "commit", "-qm", "squashed")
    e.commit(e.repo, "later.txt", "main moved on")
    sh(e.repo, "git", "push", "-q")
    e.age()
    before = sh(e.repo, "git", "count-objects")
    row = e.scan()["sq"]
    assert (row["verdict"], row["done"]) == ("safe", "squashed")
    assert sh(e.repo, "git", "count-objects") == before


def test_pushed_is_safe_unpushed_is_look(e):
    for n in ("pushed", "local"):
        e.commit(e.add(n), n + ".txt", n)
    sh(e.root / "pushed", "git", "push", "-q", "origin", "pushed")
    e.age()
    rows = e.scan()
    assert rows["pushed"]["verdict"] == "safe" and rows["pushed"]["done"] is None
    assert rows["local"]["verdict"] == "look"
    assert "REFUSED" in e.remove(e.root / "local").stdout
    assert e.scan("--offline")["pushed"]["verdict"] == "look"


def test_stale_tracking_ref_does_not_count_as_pushed(e):
    wt = e.add("ghost")
    e.commit(wt, "g.txt", "g")
    sh(wt, "git", "push", "-q", "origin", "ghost")
    sh(e.tmp / "remote.git", "git", "branch", "-D", "ghost")
    e.age()
    assert e.scan()["ghost"]["verdict"] == "look"


@pytest.mark.parametrize("kind", ["modified", "untracked"])
def test_uncommitted_is_kept_even_with_allow_look(e, kind):
    wt = e.add("dirty")
    (wt / ("base.txt" if kind == "modified" else "new.txt")).write_text("x")
    e.age()
    assert e.scan()["dirty"]["verdict"] == "keep"
    assert "REFUSED" in e.remove("--allow-look", wt).stdout and wt.exists()


def test_ignored_files(e):
    (e.repo / ".env").write_text("A=1")
    for n, text in (("same", "A=1"), ("differs", "A=2")):
        wt = e.add(n)
        (wt / ".env").write_text(text)
        (wt / "node_modules").mkdir()
        (wt / "node_modules" / "x.js").write_text("x")
    st = e.add("state")
    (st / "terraform.tfstate").write_text("{}")
    tg = e.add("tgstate") / ".terragrunt-cache" / "h"
    tg.mkdir(parents=True)
    (tg / "terraform.tfstate").write_text("{}")
    regen = e.add("regen")
    (regen / ".terraform.lock.hcl").write_text("x")
    (regen / ".terragrunt-cache" / "h").mkdir(parents=True)
    (regen / ".terragrunt-cache" / "h" / "main.tf").write_text("x")
    pub = e.add("pub")
    (pub / "public").mkdir()
    (pub / "public" / "x.html").write_text("x")
    e.age()
    assert {k: v["verdict"] for k, v in e.scan().items()} == {
        "regen": "safe", "pub": "look", "same": "safe", "differs": "look", "state": "look", "tgstate": "look"}


def test_detached_commits_are_kept(e):
    wt = e.add("det", "--detach")
    e.commit(wt, "d.txt", "d")
    e.age()
    assert e.scan()["det"]["verdict"] == "keep"
    subprocess.run(["rm", "-rf", str(wt)], check=True)
    assert e.scan()["det"]["verdict"] == "keep"


def test_gone_folder_removes_only_that_record(e):
    for n in ("gone1", "gone2"):
        subprocess.run(["rm", "-rf", str(e.add(n))], check=True)
    assert {r["verdict"] for r in e.scan().values()} == {"gone"}
    assert "REMOVED" in e.remove(e.root / "gone1").stdout
    assert list(e.scan()) == ["gone2"]


def test_recent_locked_busy_and_nested_are_kept(e):
    fresh = e.add("fresh")
    assert e.scan()["fresh"]["verdict"] == "keep"
    lock = e.add("lock")
    sh(e.repo, "git", "worktree", "lock", str(lock))
    busy = e.add("busy")
    outer = e.add("outer")
    sh(e.repo, "git", "worktree", "add", "-q", "-b", "inner", str(outer / "nested"))
    e.age()
    p = subprocess.Popen(["sleep", "60"], cwd=busy)
    try:
        rows = e.scan()
    finally:
        p.kill()
    assert rows["fresh"]["verdict"] == "safe"
    assert {rows[n]["verdict"] for n in ("lock", "busy", "outer")} == {"keep"}


def test_main_checkout_is_refused(e):
    e.add("feat")
    e.age()
    assert "REFUSED" in e.remove("--allow-look", e.repo).stdout and e.repo.exists()


def test_lock_left_by_an_exited_claude_session(e):
    dead = subprocess.Popen(["true"])
    dead.wait()
    for n, pid in (("dead", dead.pid), ("live", os.getpid())):
        sh(e.repo, "git", "worktree", "lock", "--reason", f"claude session x (pid {pid} start now)", str(e.add(n)))
    e.age()
    rows = e.scan()
    assert (rows["dead"]["verdict"], rows["live"]["verdict"]) == ("look", "keep")


def test_purged_git_file_is_look(e):
    (e.add("purged") / ".git").unlink()
    e.age()
    assert e.scan()["purged"]["verdict"] == "look"


def test_commits_after_the_pr_merged(e):
    """A fake gh reports a merged PR whose head is older than the branch."""
    wt = e.add("more")
    e.commit(wt, "a.txt", "a")
    old = sh(wt, "git", "rev-parse", "HEAD")
    e.commit(wt, "b.txt", "b")
    sh(wt, "git", "push", "-q", "origin", "more")
    e.age()
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader
    from types import SimpleNamespace
    sys.dont_write_bytecode = True
    loader = SourceFileLoader("wc", str(SCRIPT))
    m = module_from_spec(spec_from_loader("wc", loader))
    loader.exec_module(m)
    repo = m.Repo(str(e.repo))
    opts = SimpleNamespace(days=14, done_days=2, size=False)
    for sha, want in ((old, "look"), (sh(wt, "git", "rev-parse", "HEAD"), "safe")):
        repo.prs = {"more": [{"state": "MERGED", "sha": sha, "url": "u", "title": "t"}]}
        assert m.inspect(repo, repo.linked[0], opts, [])["verdict"] == want


def test_tool_settings_do_not_block_and_are_backed_up(e):
    for n in ("tool", "notes"):
        wt = e.add(n)
        (wt / ".claude").mkdir()
        (wt / ".claude" / "settings.local.json").write_text("{1}")
        (wt / ".context").mkdir()
        (wt / ".context" / "todos.md").write_text("" if n == "tool" else "remember")
    e.age()
    rows = e.scan()
    assert (rows["tool"]["verdict"], rows["notes"]["verdict"]) == ("safe", "look")
    assert "REMOVED" in e.remove(e.root / "tool").stdout
    saved = list((e.out / "backup").rglob("settings.local.json"))
    assert len(saved) == 1 and saved[0].read_text() == "{1}"


def test_sort_and_orphans(e):
    for n in ("newer", "older", "orphan"):
        e.add(n)
    e.age(20)
    admin = e.repo / ".git" / "worktrees"
    t = time.time() - 90 * 86400
    for f in (admin / "older").rglob("*"):
        os.utime(f, (t, t))
    subprocess.run(["rm", "-rf", str(admin / "orphan")], check=True)
    r = e.run("scan", "--sort", "used", "--out", e.out, e.root).stdout
    assert r.index("/older`") < r.index("/newer`")
    assert "orphan: its repo no longer has a record" in r


@pytest.mark.parametrize("flag", ["--skip-worktree", "--assume-unchanged"])
def test_edits_hidden_from_git_status_need_a_look(e, flag):
    for n in ("edited", "clean"):
        sh(e.add(n), "git", "update-index", flag, "base.txt")
    (e.root / "edited" / "base.txt").write_text("my local settings")
    e.age()
    rows = e.scan()
    assert rows["clean"]["verdict"] == "safe"
    assert rows["edited"]["verdict"] == "look" and "base.txt" in rows["edited"]["reasons"][0]
    assert "REFUSED" in e.remove(e.root / "edited").stdout
    assert sh(e.root / "edited", "git", "ls-files", "-v", "base.txt")[0] in "Sh"  # the real index is untouched


def test_sparse_checkout_is_not_a_hidden_edit(e):
    (e.repo / "sub").mkdir()
    e.commit(e.repo, "sub/big.txt", "big")
    sh(e.repo, "git", "push", "-q")
    wt = e.add("sparse")
    sh(wt, "git", "sparse-checkout", "set", "nothing-here")
    assert not (wt / "sub").exists()
    e.age()
    assert e.scan()["sparse"]["verdict"] == "safe"


@pytest.mark.parametrize("how", ["no-remote", "unreachable", "offline"])
def test_detached_commits_are_kept_when_the_remote_cannot_vouch(e, how):
    for n in ("det", "gone"):
        e.commit(e.add(n, "--detach"), n + ".txt", n)
    subprocess.run(["rm", "-rf", str(e.root / "gone")], check=True)
    if how == "no-remote":
        sh(e.repo, "git", "remote", "remove", "origin")
    elif how == "unreachable":
        (e.tmp / "remote.git").rename(e.tmp / "moved.git")
    e.age()
    flags = ["--offline"] if how == "offline" else []
    assert {r["verdict"] for r in e.scan(*flags).values()} == {"keep"}
    for n in ("det", "gone"):
        assert "REFUSED" in e.remove("--allow-look", *flags, e.root / n).stdout


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads everything")
@pytest.mark.parametrize("name", ["public", ".context"])
def test_unreadable_ignored_folder_is_look(e, name):
    d = e.add("shut") / name
    d.mkdir()
    (d / "keep.txt").write_text("x")
    e.age()
    d.chmod(0)
    try:
        assert e.scan()["shut"]["verdict"] == "look"
    finally:
        d.chmod(0o755)
