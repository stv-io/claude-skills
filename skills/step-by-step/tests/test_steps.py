import json
import pathlib
import subprocess
import sys

STEPS = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "steps.py"


def sh(*args, ok=True):
    r = subprocess.run([sys.executable, str(STEPS), *map(str, args)], capture_output=True, text=True)
    if ok:
        assert r.returncode == 0, r.stdout + r.stderr
    return r


def state(d):
    return json.loads((d / "steps.json").read_text())


def plan(tmp_path, tracker=False):
    d = tmp_path / "run"
    sh("init", d, "--title", "Demo", "--cwd", tmp_path, *(["--tracker"] if tracker else []))
    sh("add", d, "--title", "Look", "--run", "echo hello", "--readonly")
    sh("add", d, "--title", "Write", "--run", "echo x > out.txt", "--check", "test -f out.txt",
       "--changes", "writes out.txt", "--undo", "rm out.txt")
    sh("add", d, "--title", "Login", "--handoff", "aws sso login")
    return d


def test_happy_path(tmp_path):
    d = plan(tmp_path)
    r = sh("next", d)
    assert "▶ 1. Look (waiting for your go)" in r.stdout and "nothing (read-only)" in r.stdout
    r = sh("run", d, 1)
    assert "hello" in r.stdout and "✅ 1. Look" in r.stdout
    sh("next", d)
    r = sh("run", d, 2, "--approved", "yes, write it")
    assert "check passed" in r.stdout and (tmp_path / "out.txt").exists()
    s = state(d)["steps"][1]
    assert s["approved"] == "yes, write it" and (d / s["report"]).exists()
    r = sh("next", d)
    assert "you run `! aws sso login`" in r.stdout
    sh("record", d, 3, "--result", "handed-off")
    r = sh("record", d, 3, "--result", "done", "--note", "logged in")
    assert "3 of 3 done" in r.stdout and "nothing; every step is done" in r.stdout
    assert "3 of 3 done" in (d / "READOUT.md").read_text()


def test_change_step_needs_approval(tmp_path):
    d = plan(tmp_path)
    sh("run", d, 1)
    r = sh("run", d, 2, ok=False)
    assert r.returncode != 0 and "--approved" in r.stderr
    assert not (tmp_path / "out.txt").exists()


def test_steps_run_in_order(tmp_path):
    d = plan(tmp_path)
    r = sh("run", d, 2, "--approved", "yes", ok=False)
    assert "not the current step (1)" in r.stderr


def test_handoff_is_not_run_by_claude(tmp_path):
    d = plan(tmp_path)
    r = sh("run", d, 3, "--approved", "yes", "--out-of-order", ok=False)
    assert "use `record`" in r.stderr


def test_failed_check_blocks_next(tmp_path):
    d = tmp_path / "run"
    sh("init", d, "--title", "T", "--cwd", tmp_path)
    sh("add", d, "--title", "Bad", "--run", "true", "--check", "false")
    sh("add", d, "--title", "After", "--run", "true", "--readonly")
    r = sh("run", d, 1, "--approved", "go", ok=False)
    assert r.returncode == 1 and "check failed" in r.stdout
    r = sh("next", d, ok=False)
    assert "step 1 is failed" in r.stderr
    sh("skip", d, 1, "--reason", "known flaky")
    r = sh("next", d)
    assert "▶ 2. After" in r.stdout and "⏭ 1. Bad (skipped): known flaky" in r.stdout


def test_insert_only_at_or_after_current(tmp_path):
    d = plan(tmp_path)
    sh("run", d, 1)
    r = sh("add", d, "--title", "Too early", "--run", "true", "--at", 1, ok=False)
    assert "before the current step" in r.stderr
    sh("add", d, "--title", "Fix first", "--run", "true", "--at", 2)
    assert [s["title"] for s in state(d)["steps"]] == ["Look", "Fix first", "Write", "Login"]


def test_add_needs_exactly_one_kind(tmp_path):
    d = tmp_path / "run"
    sh("init", d, "--title", "T")
    assert sh("add", d, "--title", "x", ok=False).returncode != 0
    assert sh("add", d, "--title", "x", "--run", "a", "--manual", "b", ok=False).returncode != 0


def test_init_refuses_existing_plan(tmp_path):
    d = plan(tmp_path)
    assert "already started" in sh("init", d, "--title", "Again", ok=False).stderr


def test_tracker_mirror(tmp_path):
    d = plan(tmp_path, tracker=True)
    sh("next", d)
    items = {i["id"]: i for i in json.loads((d / "status.json").read_text())["items"]}
    assert items["1"]["status"] == "decision" and items["3"]["title"] == "Login"
    sh("run", d, 1)
    items = {i["id"]: i for i in json.loads((d / "status.json").read_text())["items"]}
    assert items["1"]["status"] == "done"
    assert (d / "index.html").exists()
