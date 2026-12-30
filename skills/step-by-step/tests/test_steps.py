import json
import pathlib
import subprocess
import sys
import time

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
    sh("next", d)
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


def test_insert_never_renumbers_a_step_in_flight(tmp_path):
    d = tmp_path / "run"
    sh("init", d, "--title", "T", "--cwd", tmp_path)
    sh("add", d, "--title", "Slow", "--run", "touch started; while [ ! -f go ]; do sleep 0.05; done")
    sh("next", d)
    p = subprocess.Popen([sys.executable, str(STEPS), "run", str(d), "1", "--approved", "go"], stdout=subprocess.DEVNULL)
    try:
        for _ in range(200):
            if (tmp_path / "started").exists():
                break
            time.sleep(0.05)
        assert "already running" in sh("run", d, 1, "--approved", "go", ok=False).stderr
        r = sh("add", d, "--title", "Ahead", "--run", "true", "--at", 1, ok=False)
        assert r.returncode != 0 and "step 1, which is running" in r.stderr
        sh("add", d, "--title", "Login", "--handoff", "aws sso login", "--at", 2)
    finally:
        (tmp_path / "go").touch()
        p.wait(timeout=20)
    assert [(s["title"], s["status"]) for s in state(d)["steps"]] == [("Slow", "done"), ("Login", "todo")]
    sh("record", d, 2, "--result", "handed-off")
    assert "handed-off" in sh("add", d, "--title", "Ahead", "--run", "true", "--at", 2, ok=False).stderr
    sh("record", d, 2, "--result", "failed")
    sh("add", d, "--title", "Fix first", "--run", "true", "--at", 2)


def test_run_needs_the_card_shown_first(tmp_path):
    d = plan(tmp_path)
    sh("run", d, 1)
    assert "hasn't been proposed" in sh("run", d, 2, "--approved", "yes", ok=False).stderr
    sh("next", d)
    sh("add", d, "--title", "Fix first", "--run", "true", "--at", 2)  # step 2 is now another command
    assert "hasn't been proposed" in sh("run", d, 2, "--approved", "yes", ok=False).stderr
    assert not (tmp_path / "out.txt").exists() and state(d)["steps"][2]["status"] == "todo"


def test_record_keeps_order_and_wants_evidence(tmp_path):
    d = plan(tmp_path)
    assert "not the current step (1)" in sh("record", d, 3, "--result", "done", ok=False).stderr
    assert "--note" in sh("record", d, 1, "--result", "done", ok=False).stderr
    sh("record", d, 1, "--result", "failed", "--note", "looked wrong")
    assert "--note" in sh("record", d, 1, "--result", "done", ok=False).stderr
    assert "\u2705 1. Look: user saw hello" in sh("record", d, 1, "--result", "done", "--note", "user saw hello").stdout
    assert "already done" in sh("record", d, 1, "--result", "failed", ok=False).stderr


def test_pipe_failure_binary_output_and_missing_folder(tmp_path):
    d = tmp_path / "run"
    assert "not a folder" in sh("init", d, "--title", "T", "--cwd", tmp_path / "nope", ok=False).stderr
    work = tmp_path / "work"
    work.mkdir()
    sh("init", d, "--title", "T", "--cwd", work)
    sh("add", d, "--title", "Bytes", "--run", "printf '\\377\\376ok\\n'", "--readonly")
    sh("add", d, "--title", "Pipe", "--run", "false | cat", "--readonly")
    assert "ok" in sh("run", d, 1).stdout
    work.rmdir()
    assert "is gone" in sh("run", d, 2, ok=False).stderr and state(d)["steps"][1]["status"] == "todo"
    work.mkdir()
    assert sh("run", d, 2, ok=False).returncode == 1 and state(d)["steps"][1]["status"] == "failed"
