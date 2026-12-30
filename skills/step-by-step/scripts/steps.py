#!/usr/bin/env python3
"""Drive an ordered list of steps one at a time, with a readout after each.

    steps.py init    <dir> --title T [--cwd DIR] [--tracker]
    steps.py add     <dir> --title T (--run CMD | --handoff CMD | --manual TEXT)
                     [--check CMD] [--changes TEXT] [--undo TEXT] [--readonly] [--at N]
    steps.py next    <dir>                      # propose the next step; it now waits for approval
    steps.py run     <dir> N --approved "words"  # run a proposed, approved step (neither needed if --readonly)
    steps.py record  <dir> N --result handed-off|done|failed [--note T] [--output FILE]
    steps.py skip    <dir> N --reason T
    steps.py note    <dir> N TEXT
    steps.py status  <dir>

run and record act on the current step only; --out-of-order lifts that when the user asks for it.

State lives in <dir>/steps.json; the readout is printed after every change and
written to <dir>/READOUT.md. Command output goes to <dir>/reports/. With
--tracker, the same steps are mirrored into a tracker-page in <dir>.
Python 3.9+, stdlib only.
"""
import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).absolute().parent
TRACKER = next((p for p in (HERE.parent.parent / "tracker-page/scripts/tracker.py",
                            HERE.resolve().parent.parent / "tracker-page/scripts/tracker.py",
                            pathlib.Path.home() / ".claude/skills/tracker-page/scripts/tracker.py")
                if p.exists()), None)

ICON = {"todo": "·", "waiting": "▶", "running": "⏳", "handed-off": "⏸",
        "done": "✅", "failed": "❌", "skipped": "⏭"}
TRACKER_STATUS = {"todo": "todo", "waiting": "decision", "running": "in-progress",
                  "handed-off": "in-progress", "done": "done", "failed": "blocked", "skipped": "done"}
OPEN = ("waiting", "running", "handed-off", "failed")
TAIL = 30


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def stamp_utc():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load(d):
    f = d / "steps.json"
    if not f.exists():
        sys.exit(f"no plan in {d}: run `steps.py init {d} --title ...` first")
    return json.loads(f.read_text())


def save(d, plan):
    tmp = d / "steps.json.tmp"
    tmp.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, d / "steps.json")
    (d / "READOUT.md").write_text(readout(plan) + "\n")


def tracker(d, plan, *args):
    if plan.get("tracker") and TRACKER:
        subprocess.run([sys.executable, str(TRACKER), args[0], str(d), *args[1:]],
                       check=False, stdout=subprocess.DEVNULL)


def sync_items(d, plan):
    """Re-send every step to the tracker: positions shift when a step is inserted."""
    if not plan.get("tracker"):
        return
    for i, s in enumerate(plan["steps"], 1):
        note = "; ".join(filter(None, [s.get("note"), s.get("report") and f"report: {s['report']}"]))
        tracker(d, plan, "item", str(i), "--phase", "Steps", "--title", s["title"],
                "--status", TRACKER_STATUS[s["status"]], "--note", note)


def log(d, plan, text):
    plan["log"].append({"t": now(), "text": text})
    tracker(d, plan, "log", text)


def step(plan, n):
    if not 1 <= n <= len(plan["steps"]):
        sys.exit(f"no step {n}: the plan has {len(plan['steps'])}")
    return plan["steps"][n - 1]


def current(plan):
    """The first step that is not done or skipped, as (position, step), or (None, None)."""
    for i, s in enumerate(plan["steps"], 1):
        if s["status"] not in ("done", "skipped"):
            return i, s
    return None, None


def action(s):
    if s["kind"] == "run":
        return f"Claude runs `{s['cmd']}`"
    if s["kind"] == "handoff":
        return f"you run `! {s['cmd']}`"
    return f"you do this by hand: {s['cmd']}"


def card(n, s):
    lines = [f"**Step {n}: {s['title']}**", f"- Action: {action(s)}"]
    lines.append("- Changes: " + (s.get("changes") or ("nothing (read-only)" if s.get("readonly") else "not stated")))
    if s.get("undo"):
        lines.append(f"- Undo: {s['undo']}")
    if s.get("check"):
        lines.append(f"- Check after: `{s['check']}`")
    return "\n".join(lines)


def readout(plan):
    steps = plan["steps"]
    done = sum(s["status"] in ("done", "skipped") for s in steps)
    n, cur = current(plan)
    head = f"## {plan['title']}: {done} of {len(steps)} done"
    out = [head, ""]
    for i, s in enumerate(steps, 1):
        tail = {"waiting": " (waiting for your go)", "running": " (running)",
                "handed-off": " (waiting for your output)", "failed": " (failed)",
                "skipped": " (skipped)"}.get(s["status"], "")
        extra = f": {s['note']}" if s.get("note") and s["status"] in ("done", "failed", "skipped") else ""
        out.append(f"{ICON[s['status']]} {i}. {s['title']}{tail}{extra}")
    if plan["log"]:
        out += ["", f"**Just happened** ({plan['log'][-1]['t']}): {plan['log'][-1]['text']}"]
    if cur is None:
        out += ["", "**Next:** nothing; every step is done or skipped." if steps else "**Next:** add steps."]
    elif cur["status"] == "todo":
        out += ["", f"**Next:** step {n}, {cur['title']}: {action(cur)}."]
    elif cur["status"] == "failed":
        out += ["", f"**Next:** step {n} failed. Retry it, skip it, or add a fix before it."]
    else:
        out += ["", f"**Now:** step {n}, {cur['title']}: {action(cur)}."]
    return "\n".join(out)


def show(plan):
    print(readout(plan))


def cmd_init(a):
    d = pathlib.Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    if (d / "steps.json").exists():
        sys.exit(f"{d}/steps.json exists: this plan is already started; use `status`")
    if a.cwd and not pathlib.Path(a.cwd).is_dir():
        sys.exit(f"--cwd {a.cwd} is not a folder")
    plan = {"title": a.title, "cwd": str(pathlib.Path(a.cwd or os.getcwd()).resolve()),
            "tracker": bool(a.tracker), "created": now(), "steps": [], "log": []}
    if a.tracker:
        if not TRACKER:
            sys.exit("--tracker needs the tracker-page skill installed next to this one")
        subprocess.run([sys.executable, str(TRACKER), "init", str(d), "--title", a.title,
                        "--subtitle", "Driven by step-by-step; READOUT.md has the same state"],
                       check=True, stdout=subprocess.DEVNULL)
        tracker(d, plan, "link", "Readout=READOUT.md")
    log(d, plan, f"Plan started: {a.title}")
    save(d, plan)
    show(plan)


def cmd_add(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    kinds = [(k, v) for k, v in (("run", a.run), ("handoff", a.handoff), ("manual", a.manual)) if v]
    if len(kinds) != 1:
        sys.exit("give exactly one of --run, --handoff, --manual")
    kind, cmd = kinds[0]
    s = {"title": a.title, "kind": kind, "cmd": cmd, "check": a.check, "changes": a.changes,
         "undo": a.undo, "readonly": a.readonly, "status": "todo"}
    at = len(plan["steps"]) + 1 if a.at is None else a.at
    if not 1 <= at <= len(plan["steps"]) + 1:
        sys.exit(f"--at must be between 1 and {len(plan['steps']) + 1}")
    n, _ = current(plan)
    if n is not None and at < n:
        sys.exit(f"--at {at} is before the current step {n}; steps already done stay where they are")
    for i, x in enumerate(plan["steps"], 1):
        if i >= at and x["status"] in ("running", "handed-off"):
            sys.exit(f"--at {at} would renumber step {i}, which is {x['status']}: "
                     f"add it after step {i}, or record that step's result first")
        if i >= at and x["status"] == "waiting":
            x["status"] = "todo"  # its card showed another number: propose it again
    plan["steps"].insert(at - 1, s)
    if a.at:
        log(d, plan, f"Step {at} inserted: {a.title}")
    sync_items(d, plan)
    save(d, plan)
    print(f"added step {at}: {a.title}")


def cmd_next(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    n, s = current(plan)
    if s is None:
        show(plan)
        return
    if s["status"] in ("running", "handed-off", "failed"):
        show(plan)
        sys.exit(f"\nstep {n} is {s['status']}: settle it before moving on ("
                 + ("retry with run, or skip it" if s["status"] == "failed" else "record its result") + ")")
    s["status"] = "waiting"
    log(d, plan, f"Step {n} proposed: {s['title']}")
    tracker(d, plan, "item", str(n), "--status", "decision")
    save(d, plan)
    show(plan)
    print()
    print(card(n, s))


def cmd_run(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    s = step(plan, a.n)
    cur, _ = current(plan)
    if s["kind"] != "run":
        sys.exit(f"step {a.n} is {s['kind']}: the user does it; use `record` with the result")
    if cur != a.n and not a.out_of_order:
        sys.exit(f"step {a.n} is not the current step ({cur}); pass --out-of-order if the user asked for it")
    if s["status"] in ("done", "skipped"):
        sys.exit(f"step {a.n} is already {s['status']}")
    if s["status"] == "running":
        sys.exit(f"step {a.n} is already running. If that run was cut off, check that its command has stopped, "
                 f"then `record {a.n} --result failed` and run it again")
    if not s.get("readonly"):
        if not a.approved:
            sys.exit(f"step {a.n} changes things: pass --approved with the user's words")
        if s["status"] == "todo" and not a.out_of_order:
            sys.exit(f"step {a.n} hasn't been proposed: show the user its card with `next`, then wait for their go")
    cwd = s.get("cwd") or plan["cwd"]
    if not pathlib.Path(cwd).is_dir():
        sys.exit(f"the folder commands run in is gone: {cwd}")
    s["approved"] = a.approved or "read-only step"
    s["status"] = "running"
    s["started"] = now()
    log(d, plan, f"Step {a.n} started ({'approved: ' + a.approved if a.approved else 'read-only'}): {s['title']}")
    tracker(d, plan, "item", str(a.n), "--status", "in-progress")
    save(d, plan)

    reports = d / "reports"
    reports.mkdir(exist_ok=True)
    stamp = stamp_utc()
    report = reports / f"{stamp}-step{a.n}.txt"
    with report.open("w") as f:
        f.write(f"$ {s['cmd']}\n# cwd: {cwd}\n# started: {s['started']}\n\n")
        f.flush()
        code = subprocess.run(["bash", "-o", "pipefail", "-c", s["cmd"]], cwd=cwd, stdout=f, stderr=subprocess.STDOUT).returncode
        f.write(f"\n# exit: {code}\n")
        check_code = None
        if s.get("check") and code == 0:
            f.write(f"\n$ {s['check']}   # check\n")
            f.flush()
            check_code = subprocess.run(["bash", "-c", s["check"]], cwd=cwd, stdout=f,
                                        stderr=subprocess.STDOUT).returncode
            f.write(f"\n# check exit: {check_code}\n")

    plan = load(d)  # the user may have added notes meanwhile
    s = step(plan, a.n)
    s.update(finished=now(), exit=code, check_exit=check_code, report=str(report.relative_to(d)))
    ok = code == 0 and check_code in (None, 0)
    s["status"] = "done" if ok else "failed"
    if code != 0:
        s["note"] = f"exit {code}"
    elif check_code not in (None, 0):
        s["note"] = f"ran, but the check failed (exit {check_code})"
    else:
        s["note"] = "check passed" if check_code == 0 else "exit 0, no check"
    log(d, plan, f"Step {a.n} {s['status']}, {s['note']}: {s['title']} (report: {s['report']})")
    tracker(d, plan, "item", str(a.n), "--status", TRACKER_STATUS[s["status"]],
            "--note", f"{s['note']}; report: {s['report']}")
    save(d, plan)
    print("\n".join(report.read_text(errors="replace").splitlines()[-TAIL:]))
    print(f"\n(full output: {report})\n")
    show(plan)
    if not ok:
        sys.exit(1)


def cmd_record(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    s = step(plan, a.n)
    cur, _ = current(plan)
    if s["status"] in ("done", "skipped"):
        sys.exit(f"step {a.n} is already {s['status']}; add a `note` instead")
    if cur != a.n and not a.out_of_order:
        sys.exit(f"step {a.n} is not the current step ({cur}); pass --out-of-order if the user asked for it")
    if a.output and not pathlib.Path(a.output).is_file():
        sys.exit(f"--output {a.output} is not a file")
    if a.result == "done" and not a.note and (s["kind"] == "run" or s["status"] == "failed"):
        sys.exit(f"step {a.n} {'failed' if s['status'] == 'failed' else 'was not finished by `run`'}: "
                 "say with --note what shows it is done")
    if a.result == "handed-off":
        if s["kind"] == "run":
            sys.exit(f"step {a.n} is Claude's to run; use `run`")
        s["status"] = "handed-off"
        log(d, plan, f"Step {a.n} handed to the user: {s['title']}")
    else:
        s["status"] = a.result
        s["finished"] = now()
        s["note"] = a.note or ""
        if a.output:
            reports = d / "reports"
            reports.mkdir(exist_ok=True)
            dest = reports / f"{stamp_utc()}-step{a.n}.txt"
            dest.write_text(pathlib.Path(a.output).read_text(errors="replace"))
            s["report"] = str(dest.relative_to(d))
        log(d, plan, f"Step {a.n} {a.result}" + (f", {a.note}" if a.note else "") + f": {s['title']}")
    tracker(d, plan, "item", str(a.n), "--status", TRACKER_STATUS[s["status"]], "--note", s.get("note") or "")
    save(d, plan)
    show(plan)


def cmd_skip(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    s = step(plan, a.n)
    if s["status"] in ("done", "running"):
        sys.exit(f"step {a.n} is {s['status']}; it can't be skipped")
    s["status"], s["note"] = "skipped", a.reason
    log(d, plan, f"Step {a.n} skipped, {a.reason}: {s['title']}")
    tracker(d, plan, "item", str(a.n), "--status", "done", "--note", f"skipped: {a.reason}")
    save(d, plan)
    show(plan)


def cmd_note(a):
    d = pathlib.Path(a.dir)
    plan = load(d)
    s = step(plan, a.n)
    s["note"] = a.text
    log(d, plan, f"Step {a.n} note: {a.text}")
    tracker(d, plan, "item", str(a.n), "--note", a.text)
    save(d, plan)
    show(plan)


def cmd_status(a):
    show(load(pathlib.Path(a.dir)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("dir"); p.add_argument("--title", required=True)
    p.add_argument("--cwd", help="where commands run (default: the current folder)")
    p.add_argument("--tracker", action="store_true", help="mirror the steps into a tracker-page in <dir>")
    p = sub.add_parser("add"); p.add_argument("dir"); p.add_argument("--title", required=True)
    p.add_argument("--run", help="a command Claude runs after approval")
    p.add_argument("--handoff", help="a command the user runs (e.g. needs sudo or an interactive login)")
    p.add_argument("--manual", help="something the user does by hand")
    p.add_argument("--check", help="a command that confirms the step worked (exit 0)")
    p.add_argument("--changes", help="what the step changes, in plain words")
    p.add_argument("--undo", help="how to undo it, or 'cannot be undone'")
    p.add_argument("--readonly", action="store_true", help="changes nothing; may run without --approved")
    p.add_argument("--at", type=int, help="insert at this position instead of at the end")
    p = sub.add_parser("next"); p.add_argument("dir")
    p = sub.add_parser("run"); p.add_argument("dir"); p.add_argument("n", type=int)
    p.add_argument("--approved", help="the user's words approving this step")
    p.add_argument("--out-of-order", action="store_true")
    p = sub.add_parser("record"); p.add_argument("dir"); p.add_argument("n", type=int)
    p.add_argument("--result", required=True, choices=("handed-off", "done", "failed"))
    p.add_argument("--note"); p.add_argument("--output", help="a file holding what the user's command printed")
    p.add_argument("--out-of-order", action="store_true")
    p = sub.add_parser("skip"); p.add_argument("dir"); p.add_argument("n", type=int); p.add_argument("--reason", required=True)
    p = sub.add_parser("note"); p.add_argument("dir"); p.add_argument("n", type=int); p.add_argument("text")
    p = sub.add_parser("status"); p.add_argument("dir")
    a = ap.parse_args(argv)
    globals()["cmd_" + a.cmd](a)


if __name__ == "__main__":
    main()
