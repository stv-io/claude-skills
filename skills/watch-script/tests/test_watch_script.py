"""The template with fake checks filled in, run for real: piped, and in pseudo-terminals of several sizes."""
import fcntl
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import termios
import time
from pathlib import Path

import pytest

TEMPLATE = (Path(__file__).resolve().parent.parent / "template.sh").read_text()
START, END = "# ---- fill in", "# ---- template: do not edit"
BASHES = sorted({b for b in ("/bin/bash", shutil.which("bash")) if b})     # macOS: 3.2 and a newer one

HEAD = 'NAME=demo ABOUT="watches fake things" ACCESS="nothing" EXPECT="" INTERVAL=1 TIMEOUT=2\n' \
       'credentials() { :; }\ntarget() { echo "host: a"; }\n'


def check(name, body, title=None, keep=""):
    return f'check {name} "{title or name}" {keep}\n{name}() {{ {body}; }}\n'


@pytest.fixture
def script(tmp_path):
    def make(*checks, head=HEAD):
        path = tmp_path / "demo.sh"
        path.write_text(TEMPLATE[:TEMPLATE.index(START)] + head + "".join(checks) + TEMPLATE[TEMPLATE.index(END):])
        return path
    return make


def run(path, *args, bash="/bin/bash", **kw):
    r = subprocess.run([bash, str(path), *args], capture_output=True, text=True, timeout=20, **kw)
    return r.returncode, r.stdout, r.stderr


class Terminal:
    """Runs a script in a pseudo-terminal; `frame()` is the last full screen it drew."""

    def __init__(self, path, *args, cols=80, rows=24):
        self.raw = b""
        self.pid, self.fd = pty.fork()
        if not self.pid:
            time.sleep(0.2)     # let the parent set the size
            os.environ.pop("NO_COLOR", None)
            os.environ["TERM"] = "xterm"
            os.execv("/bin/bash", ["/bin/bash", str(path), *args])
        self.size(cols, rows)

    def size(self, cols, rows):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    return
                if not data:
                    return
                self.raw += data

    def frames(self):
        text = re.sub(r"\033\[[\d;]*m", "", self.raw.decode("utf-8", "replace"))
        return [f.replace("\033[K", "").split("\r\n") for f in re.findall(r"\033\[H(.*?)\033\[J", text, re.S)]

    def frame(self):
        return self.frames()[-1]

    def until(self, test, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            self.pump(0.1)
            if self.frames() and test("\n".join(self.frame())):
                return self.frame()
        raise AssertionError("never drawn; last screen:\n" + "\n".join(self.frame() if self.frames() else []))

    def stop(self, sig=signal.SIGINT):
        if sig == signal.SIGINT:
            os.write(self.fd, b"\x03")
        else:
            os.kill(self.pid, sig)
        end = time.time() + 5
        while time.time() < end:
            self.pump(0.05)
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            if pid:
                self.pid = 0
                return os.WEXITSTATUS(status)
        raise AssertionError("still running")


@pytest.fixture
def terminal():
    open_ones = []

    def make(*a, **kw):
        open_ones.append(Terminal(*a, **kw))
        return open_ones[-1]
    yield make
    for t in open_ones:
        if t.pid:
            t.stop(signal.SIGTERM)
        os.close(t.fd)


def unique_sleep(n):
    """A sleep that only this test process runs, so parallel runs don't see each other's."""
    return f"sleep {n}.{os.getpid()}"


def running(marker):
    return subprocess.run(["pgrep", "-f", marker], capture_output=True, text=True).stdout.split()


# --- one snapshot ---
@pytest.mark.parametrize("bash", BASHES)
def test_once_shows_everything_in_order(script, bash):
    rc, out, _ = run(script(check("a", "seq 1 60"), check("b", ":")), "--once", bash=bash)
    assert rc == 0
    assert "host: a" in out and "all checks ran" in out and "\n60\n" in out and "(empty)" in out
    assert out.index("== a") < out.index("== b") and "\033" not in out


def test_piped_output_is_one_snapshot_without_asking(script):
    assert run(script(check("a", "echo hi")))[0] == 0


def test_an_error_behind_a_filter_is_shown_and_counted(script):
    rc, out, _ = run(script(check("login", "{ echo 'You must be logged in' >&2; false; } | awk '/green/'")), "--once")
    assert rc == 1
    assert "1 FAILED: login" in out and "You must be logged in" in out and "(empty)" not in out


def test_warnings_show_without_failing(script):
    rc, out, _ = run(script(check("w", "echo row; echo careful >&2")), "--once")
    assert rc == 0 and "careful" in out and "row" in out


def test_failure_without_a_message_says_so(script):
    assert "exit 3, with no error message" in run(script(check("a", "return 3")), "--once")[1]


def test_repeated_errors_become_one_line(script):
    body = "for i in 1 2 3 4 5; do echo \"E09:5$i retry failed\" >&2; done; echo 'connection refused' >&2; false"
    out = run(script(check("a", body)), "--once")[1]
    assert out.count("retry failed") == 1 and "(x5)" in out and "connection refused" in out


def test_a_hung_check_is_stopped_with_all_its_processes(script):
    began, mark = time.time(), unique_sleep(87)
    rc, out, _ = run(script(check("hang", f"echo partial; {mark} | cat"), check("ok", "echo fine")), "--once")
    assert rc == 1 and "timed out after 2s" in out and "partial" in out and "fine" in out
    assert time.time() - began < 6 and not running(mark)


def test_checks_run_in_parallel(script):
    began = time.time()
    run(script(*(check(f"s{i}", "sleep 1") for i in range(6))), "--once")
    assert time.time() - began < 4


def test_head_cutting_a_command_off_is_not_a_failure(script):
    assert run(script(check("a", "yes | head -3")), "--once")[0] == 0


def test_colours_and_progress_bars_are_cleaned(script):
    out = run(script(check("a", r"printf '\033[31mred\033[0m\n10%%\r99%%\r100%%\n'")), "--once")[1]
    assert "\nred\n100%\n" in out


def test_huge_output_is_capped(script):
    out = run(script(check("a", "yes x | head -c 3000000")), "--once")[1]
    assert "output over 1 MB" in out and len(out) < 1_300_000


# --- options ---
def test_only_sets_full_and_skips_the_rest(script):
    path = script(check("a", 'echo "full=$FULL"'), check("b", "echo other"))
    assert "full=0" in run(path, "--once")[1]
    out = run(path, "--once", "--only", "a")[1]
    assert "full=1" in out and "other" not in out


def test_help_and_list_describe_this_script(script):
    path = script(check("pods", "echo hi", "Pods (empty = good)"))
    out = run(path, "--help")[1]
    assert "watches fake things" in out and "Pods (empty = good)" in out and "demo.sh --only pods" in out
    assert "echo hi" in run(path, "--list")[1]


@pytest.mark.parametrize("args", [["0.x"], ["--nope"], ["--only", "zz"], ["--only"], ["5."], ["-1"]])
def test_bad_arguments(script, args):
    rc, out, err = run(script(check("a", "echo hi")), *args)
    assert rc == 2 and err and not out


def test_the_unfilled_template_refuses_to_run(tmp_path):
    (tmp_path / "t.sh").write_text(TEMPLATE)
    assert run(tmp_path / "t.sh")[0] == 2


# --- access ---
def test_credentials_reach_the_checks_and_can_refuse(script):
    head = HEAD.replace("credentials() { :; }", "credentials() { CTX='a b'; }")
    assert "ctx=a b" in run(script(check("a", 'echo "ctx=$CTX"'), head=head), "--once")[1]
    head = HEAD.replace("credentials() { :; }", "credentials() { echo 'run: tunnel up' >&2; return 1; }")
    rc, out, err = run(script(check("a", "echo hi"), head=head), "--once")
    assert rc == 1 and "run: tunnel up" in err and not out


def test_the_wrong_target_is_called_out(script):
    out = run(script(check("a", ":"), head=HEAD.replace('EXPECT=""', 'EXPECT="host: b"')), "--once")[1]
    assert "host: a (EXPECTED host: b)" in out


def test_works_from_another_directory(script, tmp_path):
    path = script(check("a", "echo hi"))
    assert run(path.name, "--once", cwd=path.parent)[0] == 0


# --- the live screen ---
def test_something_is_on_screen_while_checks_are_still_running(script, terminal):
    t = terminal(script(check("slow", "sleep 1.5; echo done-now", "Slow one"), check("quick", "echo q", "Quick one")))
    first = t.until(lambda s: "Slow one" in s, 3)
    assert any("Slow one  running" in x for x in first)
    t.until(lambda s: "done-now" in s)


def test_a_slow_check_does_not_hold_back_a_quick_one(script, terminal, tmp_path):
    t = terminal(script(check("slow", "sleep 1.8; echo s"),
                        check("quick", f"echo x >> {tmp_path}/n; wc -l < {tmp_path}/n")), "0.2")
    t.pump(3.5)
    assert len((tmp_path / "n").read_text().split()) >= 7


SIZES = [(200, 50), (120, 40), (80, 24), (60, 15), (40, 10), (25, 5)]


@pytest.mark.parametrize("cols,rows", SIZES)
def test_it_always_fits_the_window(script, terminal, cols, rows):
    t = terminal(script(check("apps", "seq 1 40"), check("deploys", "seq 1 40"), check("nodes", "seq 1 5"),
                        check("bad", "echo why-it-failed >&2; false"),
                        check("events", "for i in 1 2 3 4 5 6; do printf '%s ' $i {1..60}; echo; done", keep="end")),
                 cols=cols, rows=rows)
    t.until(lambda s: "FAILED: bad" in s)
    t.pump(0.5)
    for f in t.frames():
        assert len(f) <= rows and max(map(len, f)) < cols
    assert t.frame()[0].startswith("demo")
    if rows >= 15:
        assert "why-it-failed" in "\n".join(t.frame())


def test_a_wide_window_uses_columns_and_hides_nothing(script, terminal):
    t = terminal(script(*(check(n, "seq 1 20") for n in ("a", "b", "c"))), cols=150, rows=26)
    f = t.until(lambda s: "all checks ran" in s and "== a" in s)
    assert "== a" in f[1] and "== b" in f[1] and "== c" in f[1]
    assert "more (" not in "\n".join(f)


def test_columns_keep_the_order_and_wide_sections_go_below(script, terminal):
    t = terminal(script(check("a", "seq 1 6", "Rather long title for a small section"), check("b", "seq 1 6"),
                        check("tiny", ":"), check("wide", "printf 'x%.0s' {1..130}")), cols=150, rows=40)
    f = t.until(lambda s: "all checks ran" in s and "== a" not in s and "== Rather" in s)
    assert f[1].startswith("== Rather") and "== b" in f[1]
    assert any(x.startswith("== wide") for x in f) and f[-1].startswith("xxx")


def test_a_cut_error_keeps_its_last_line(script, terminal):
    words = "one two three four five six seven eight nine ten eleven twelve"
    t = terminal(script(check("bad", f"for w in {words}; do echo $w >&2; done; false")), cols=60, rows=8)
    text = "\n".join(t.until(lambda s: "== bad" in s))
    assert "twelve" in text and "more (--only bad)" in text


def test_cut_sections_say_what_is_missing(script, terminal):
    t = terminal(script(check("long", "seq 1 50"), check("log", "seq 101 150", keep="end")), cols=30, rows=20)
    text = "\n".join(t.until(lambda s: "more (" in s))
    more = int(re.search(r"… (\d+) more \(--only long\)", text)[1])
    earlier = int(re.search(r"… (\d+) earlier \(--only log\)", text)[1])
    lines = text.split("\n")
    assert str(50 - more) in lines and str(51 - more) not in lines
    assert "150" in lines and str(101 + earlier) in lines and str(100 + earlier) not in lines


def test_sections_stay_put_when_rows_change(script, terminal):
    t = terminal(script(check("a", "seq 1 $((RANDOM % 5 + 8))"), check("b", "seq 1 $((RANDOM % 5 + 8))"),
                        check("c", "seq 1 $((RANDOM % 5 + 8))")), "0.2", cols=100, rows=20)
    t.until(lambda s: "all checks ran" in s and "== a" in s)
    t.raw = b""
    t.pump(2)
    where = {tuple((x.index("== b"), i) for i, x in enumerate(f) if "== b" in x) for f in t.frames()}
    assert len(t.frames()) > 3 and len(where) == 1


def test_resizing_redraws_at_once(script, terminal):
    t = terminal(script(check("a", "seq 1 20"), check("b", "seq 1 20")), "60", cols=120, rows=24)
    t.until(lambda s: "== a" in s)
    t.size(40, 12)
    began = time.time()
    t.until(lambda s: "more (" in s and len(s.split("\n")) <= 12)
    assert time.time() - began < 2


@pytest.mark.parametrize("sig,rc", [(signal.SIGINT, 0), (signal.SIGTERM, 143), (signal.SIGHUP, 129)])
def test_stopping_leaves_nothing_running_and_restores_the_screen(script, terminal, sig, rc):
    mark = unique_sleep(100 + sig)
    t = terminal(script(check("hang", f"{mark} | cat"), check("ok", "echo fine")), "30")
    t.until(lambda s: "ok" in s)
    assert running(mark)
    assert t.stop(sig) == rc
    assert not running(mark)
    assert t.raw.rindex(b"\033[?1049l") > t.raw.rindex(b"\033[?1049h") and b"\033[?25h" in t.raw
