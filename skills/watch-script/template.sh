#!/usr/bin/env bash
# Read-only: every check below only looks, nothing here changes anything.
CHECKS=() TITLES=() KEEP=()
check() { CHECKS+=("$1"); TITLES+=("$2"); KEEP+=("${3:-start}"); }

# ---- fill in: what to watch ----
NAME="..."                             # short name, shown in the header
ABOUT="..."                            # "watches a, b and c", shown by --help
ACCESS="your shell's current access"   # how it gets access, shown by --help
EXPECT=""                              # what target() should print; the header turns red if it differs
INTERVAL=10                            # seconds between refreshes, 0.1 or more
TIMEOUT=15                             # seconds before a check is stopped

# Runs once at the start. Variables set here reach every check. Return 1 to stop, after saying why.
credentials() { :; }
# One line for the header: which cluster, account or host this looks at.
target() { echo "$(hostname)"; }

# check NAME "Title that says what good looks like" [end]
# NAME() { any command; }
# "end" keeps the last rows, not the first, when the section has to be cut (logs, events).
# $FULL is 1 under --only: print every row then, a summary otherwise.

# ---- template: do not edit below this line ----
usage() {
  local me; me=$(basename "$0")
  cat <<EOF
$NAME: $ABOUT. Read-only.
Runs against: $ACCESS

Usage: $me [seconds] [options]
  [seconds]      time between refreshes, 0.1 or more (default $INTERVAL); Ctrl-C stops
  --once         one snapshot in one column, nothing cut, then exit (1 if a check failed)
  --only NAME    only this check, with every row; can be repeated
  --list         the checks, and the commands behind each one
  -h, --help     this text

Checks:
$(for i in "${!CHECKS[@]}"; do printf '  %-14s %s\n' "${CHECKS[$i]}" "${TITLES[$i]}"; done)

Examples:
  $me                     refresh every $INTERVAL s
  $me 0.5                 refresh twice a second; a slower check runs at its own pace
  $me --only ${CHECKS[0]}
  $me --once > before.txt
EOF
}

die() { echo "$(basename "$0"): $*" >&2; exit 2; }

main() {
  if [ "${1:-}" = __run ]; then set -o pipefail; "$2"; exit; fi

  local once=0 only=() i n args=() number='^[0-9]*\.?[0-9]+$'
  [ ${#CHECKS[@]} -gt 0 ] || die "no checks defined"
  for n in "${CHECKS[@]}"; do declare -F "$n" >/dev/null || die "check '$n' has no function"; done
  while [ $# -gt 0 ]; do
    case "$1" in
      -h|--help) usage; exit 0 ;;
      --list)
        for i in "${!CHECKS[@]}"; do
          printf '# %s\n' "${TITLES[$i]}"; declare -f "${CHECKS[$i]}"; echo
        done; exit 0 ;;
      --once) once=1 ;;
      --only)
        [ $# -gt 1 ] || die "--only needs a check: ${CHECKS[*]}"
        case " ${CHECKS[*]} " in *" $2 "*) only+=("$2") ;; *) die "no check '$2'. There is: ${CHECKS[*]}" ;; esac
        shift ;;
      *) [[ $1 =~ $number ]] || die "don't know '$1', see --help"; INTERVAL=$1 ;;
    esac
    shift
  done
  command -v python3 >/dev/null || die "needs python3"

  FULL=0; [ ${#only[@]} -eq 0 ] || FULL=1
  export FULL
  for i in "${!CHECKS[@]}"; do
    n=${CHECKS[$i]}
    [ $FULL = 0 ] || case " ${only[*]} " in *" $n "*) ;; *) continue ;; esac
    args+=("$n" "${TITLES[$i]}" "${KEEP[$i]}")
  done
  [ ! -t 2 ] || printf '%s: starting...\r' "$NAME" >&2
  set -a; credentials || exit 1; set +a

  local prog
  IFS= read -r -d '' prog <<'PYTHON'
import itertools, os, re, selectors, signal, subprocess, sys, time, unicodedata

bash, script, name, expect = sys.argv[1:5]
every, timeout = max(0.1, float(sys.argv[5])), float(sys.argv[6])
full, spec = sys.argv[8] == "1", sys.argv[9:]
live = sys.argv[7] == "0" and sys.stdout.isatty()      # piped output gets one snapshot
color = sys.stdout.isatty() and "NO_COLOR" not in os.environ
MAX_BYTES = 1_000_000                                  # kept per check and run
GUTTER = 3                                             # columns between two sections


# --- text ---
def width(s):
    if s.isascii():
        return len(s)
    return sum(0 if unicodedata.combining(c) or unicodedata.category(c) in ("Mn", "Cf")
               else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def cut(s, w):
    if width(s) <= w:
        return s
    s = s[:max(0, w)]
    while s and width(s) > w - 1:
        s = s[:-1]
    return s + "…" if w > 0 else ""


def wrap(s, w):
    out = []
    while width(s) > w > 0:
        n = w
        while n > 1 and width(s[:n]) > w:
            n -= 1
        space = s.rfind(" ", 0, n + 1)
        n = space if space > n // 2 else n
        out.append(s[:n])
        s = s[n:].lstrip(" ")
    return out + [s]


def paint(style, s):
    return f"\033[{style}m{s}\033[0m" if color and style and s else s


def clean(raw):
    """Output as plain lines: no colours, cursor moves, progress-bar rewrites or tabs."""
    s = raw.decode("utf-8", "replace")
    s = re.sub(r"\033\][^\a\033]*(\a|\033\\)|\033\[[0-?]*[ -/]*[@-~]|\033.", "", s)
    s = re.sub(r"[^\n]*\r(?!\n)", "", re.sub(r"\r+\n", "\n", s))
    lines = [re.sub(r"[\x00-\x1f\x7f-\x9f]", "", x.expandtabs(8)).rstrip() for x in s.split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    while lines and not lines[0]:
        lines.pop(0)
    return lines


def squeeze(lines):
    """One line for a run of lines that differ only in their numbers, as retries do."""
    out = []
    for _, same in itertools.groupby(lines, lambda x: re.sub(r"\d+", "0", x)):
        same = list(same)
        out.append(same[-1] + (f" (x{len(same)})" if len(same) > 1 else ""))
    return out


# --- checks ---
class Check:
    def __init__(self, name, title="", keep="start", every=every):
        self.name, self.title, self.keep, self.every = name, title, keep, every
        self.out, self.err, self.bad, self.took, self.done = [], [], False, 0, False
        self.proc, self.started = None, 0

    def start(self):
        # Its own session: the whole group can be stopped, and nothing can prompt on the terminal.
        self.started, self.late, self.ended, self.raw = time.time(), 0, 0, {"out": b"", "err": b""}
        self.proc = subprocess.Popen([bash, script, "__run", self.name], stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        self.pipes = {"out": self.proc.stdout, "err": self.proc.stderr}
        for key, pipe in self.pipes.items():
            sel.register(pipe, selectors.EVENT_READ, (self, key))

    def kill(self, sig):
        try:
            os.killpg(self.proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def read(self, key):
        data = os.read(self.pipes[key].fileno(), 65536)
        if not data:
            self.close(key)
        elif len(self.raw[key]) < MAX_BYTES:
            self.raw[key] += data

    def close(self, key):
        pipe = self.pipes.pop(key)
        sel.unregister(pipe)
        pipe.close()

    def poll(self):
        """Move a running check along. True when it has just finished."""
        now = time.time()
        if not self.ended:
            if self.proc.poll() is not None:
                self.ended = now
                self.kill(signal.SIGTERM)              # anything it left in the background
            elif self.late and now - self.late > 1:
                self.kill(signal.SIGKILL)
            elif not self.late and now - self.started > timeout:
                self.late = now
                self.kill(signal.SIGTERM)
        if not self.ended or (self.pipes and now - self.ended < 0.5):
            return False
        for key in list(self.pipes):
            self.close(key)
        rc = self.proc.returncode
        rc = 0 if rc in (141, -signal.SIGPIPE) else rc      # `cmd | head` cuts cmd off, which is fine
        err = squeeze(clean(self.raw["err"]))
        if self.late:
            err.append(f"timed out after {timeout:g}s")
        if max(map(len, self.raw.values())) >= MAX_BYTES:
            err.append("output over 1 MB, the rest was dropped")
        if rc and not err:
            err.append(f"exit {rc}, with no error message")
        self.out, self.err, self.bad = clean(self.raw["out"]), err, bool(rc or self.late)
        self.took, self.done, self.proc = self.ended - self.started, True, None
        return True

    def note(self):
        if self.proc and time.time() - self.started > 2:
            return f"running {time.time() - self.started:.0f}s"
        return "FAILED" if self.bad else f"{self.took:.1f}s" if self.done else "running"

    def body(self, w):
        """Rows as (style, text). Errors are wrapped, not cut, and come first when the check failed."""
        if not self.done:
            return [("2", "...")]
        out = [("", x) for x in self.out]
        err = [("31" if self.bad else "33", y) for x in self.err for y in wrap(x, w)]
        return (err + out if self.bad else out + err) or [("2", "(empty)")]

    def section(self, w, cap=None):
        note, rows = self.note(), self.body(w)
        title = cut(f"== {self.title} ", w - len(note) - 1)
        bar = title + "=" * (w - width(title) - len(note) - 1) + " " + note
        if cap is not None and len(rows) > cap:
            how = f"--once --only {self.name}" if full else f"--only {self.name}"
            gone = len(rows) - cap + 1
            errors = sum(style == "31" for style, _ in rows)
            if self.bad and errors >= cap:                       # the last error line says the most
                rows = [("2", f"… {gone} more ({how})")] + rows[errors - cap + 1:errors]
            elif self.keep == "end" and not self.bad:
                rows = [("2", f"… {gone} earlier ({how})")] + rows[gone:]
            else:
                rows = rows[:cap - 1] + [("2", f"… {gone} more ({how})")]
        return [("1;31" if self.bad else "1;36", bar)] + rows

    def natural(self):
        """The width at which nothing is cut. Errors wrap, so they don't ask for more than 60."""
        return max([width(self.title) + 16] + [width(x) for x in self.out] + [min(60, width(x)) for x in self.err])


# --- layout: narrow sections in columns, wide ones below at full width ---
class Layout:
    def __init__(self, columns, widths, below, w):
        self.columns, self.widths, self.below, self.w = columns, widths, below, w

    def rows(self, c, w, caps):
        n = len(c.body(w))
        return 1 + min(n, caps.get(c, n))

    def heights(self, gap, caps):
        cols = [sum(self.rows(c, w, caps) for c in col) + gap * (len(col) - 1)
                for col, w in zip(self.columns, self.widths)]
        return cols, sum(self.rows(c, self.w, caps) + gap for c in self.below)

    def height(self, gap, caps={}):
        cols, below = self.heights(gap, caps)
        return max(cols) + below

    def fits_width(self):
        return all(c.natural() <= w or w >= self.w for col, w in zip(self.columns, self.widths) for c in col)


def splits(items, k):
    """Every way to split a list, in order, into k non-empty runs."""
    for cuts in itertools.combinations(range(1, len(items)), k - 1):
        edges = (0, *cuts, len(items))
        yield [items[a:b] for a, b in zip(edges, edges[1:])]


def best_layout(w, h):
    """The layout that hides the fewest rows, then the shortest; a column has to save more than 2 rows."""
    natural = {c: c.natural() for c in checks}
    rows = {c: 1 + len(c.body(min(w, natural[c]))) for c in checks}
    best = None
    for limit in sorted(set(natural.values())):
        narrow = [c for c in checks if natural[c] <= limit]
        below = [c for c in checks if natural[c] > limit]
        low = sum(rows[c] + 1 for c in below)
        for k in range(1, 1 + (min(4, len(narrow)) if len(narrow) <= 16 else 1)):
            for cols in splits(narrow, k):
                widths = [max(natural[c] for c in col) for col in cols]
                spare = w - sum(widths) - GUTTER * (k - 1)
                if spare < 0 and k > 1 or k == 1 and below:      # one column is for everything, in order
                    continue
                height = max(sum(rows[c] + 1 for c in col) - 1 for col in cols) + low
                score = (max(0, height - h), height + 2 * k, k)
                if best is None or score < best[0]:
                    best = (score, cols, [w] if k == 1 else [x + spare // k for x in widths], below)
    return Layout(*best[1:], w)


layout = shape = None


def pick_layout(w, h):
    """Keep the current layout, so sections stay put, until it stops fitting."""
    global layout, shape
    now = (w, h, [(c.natural(), len(c.body(w))) for c in checks])
    if now == shape:
        return layout
    resized = shape is None or shape[:2] != now[:2]
    shape = now
    if not resized and layout.fits_width() and layout.height(1) <= h:
        return layout
    new = best_layout(w, h)
    hidden = lambda l: max(0, l.height(1) - h)
    if resized or not layout.fits_width() or hidden(new) < hidden(layout) - 2:
        layout = new
    return layout


def shorten(l, h, gap):
    """How many rows each section may show. The longest gives way first, failed ones last."""
    caps = {}
    while l.height(gap, caps) > h:
        cols, _ = l.heights(gap, caps)
        for least, failed in ((3, False), (2, False), (3, True), (1, False), (1, True)):
            def longest(items, w):
                sizes = [(l.rows(c, w, caps) - 1, -i, c) for i, c in enumerate(items) if failed or not c.bad]
                return max([s for s in sizes if s[0] > least], default=None)
            below = longest(l.below, l.w)
            tall = [longest(col, w) for col, w, x in zip(l.columns, l.widths, cols) if x == max(cols)]
            if all(tall) and (not below or min(t[0] for t in tall) >= below[0]):
                caps.update((c, n - 1) for n, _, c in tall)
            elif below:
                caps[below[2]] = below[0] - 1
            else:
                continue
            break
        else:
            break
    return caps


def draw(w, h):
    l = pick_layout(w, h)
    gap = 1 if l.height(1) <= h else 0
    caps = shorten(l, h, gap)
    blank = [("", "")] * gap
    cells = []
    for col, cw in zip(l.columns, l.widths):
        cell = []
        for c in col:
            cell += (blank if cell else []) + c.section(cw, caps.get(c))
        cells.append(cell)
    out = []
    for row in itertools.zip_longest(*cells, fillvalue=("", "")):
        line = ""
        for (style, s), cw in zip(row, l.widths):
            s = cut(s, cw)
            line += paint(style, s) + " " * (cw - width(s) + GUTTER)
        out.append(line.rstrip(" "))
    for c in l.below:
        out += [""] * gap + [paint(style, cut(s, w)) for style, s in c.section(w, caps.get(c))]
    if len(out) > h:
        out = out[:max(0, h - 1)] + [paint("1;31", cut("… window too small for all checks", w))]
    return out


def header(w):
    head = f"{name} · {time.strftime('%H:%M:%S UTC', time.gmtime(stamp))}" + (f" · every {every:g}s" if live else "")
    where, wrong = (target.out or [""])[0], target.bad
    if target.bad:
        where = "target unknown: " + target.err[0]
    elif not target.done:
        where = "..."
    elif expect and where != expect:
        where, wrong = f"{where} (EXPECTED {expect})", True
    lines, left = [paint("1", cut(head, w))], w - width(head) - 3 - width(where)
    if left >= 0:
        lines[0] += paint("1", " · ") + paint("1;31" if wrong else "1", where)
    else:
        lines.append(paint("1;31" if wrong else "1", cut(where, w)))
    failed = [c.name for c in checks if c.bad]
    if failed:
        lines.append(paint("1;31", cut(f"{len(failed)} FAILED: {', '.join(failed)}", w)))
    elif left >= 17 and all(c.done for c in checks):
        lines[0] += paint("1", " · ") + paint("32", "all checks ran")
    return lines


def starting(w, h):
    """The first seconds: what has answered and what is still running."""
    lines = header(w) + [""]
    for c in checks:
        mark = paint("31", "x") if c.bad else paint("32", "✓") if c.done else "·"
        lines.append(f"{mark} " + cut(f"{c.title}  {c.note()}", w - 2))
    return lines[:h]


# --- main loop ---
sel = selectors.DefaultSelector()
checks = [Check(*spec[i:i + 3]) for i in range(0, len(spec), 3)]
target = Check("target", every=max(every, 10))
everything = [target] + checks
stamp, frame, quit_by = time.time(), None, 0


def on_signal(sig, _):
    global quit_by
    if sig != signal.SIGWINCH:
        quit_by = sig


wake_r, wake_w = os.pipe()             # signals end the wait below at once
os.set_blocking(wake_r, False), os.set_blocking(wake_w, False)
signal.set_wakeup_fd(wake_w)
sel.register(wake_r, selectors.EVENT_READ, None)
for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGWINCH):
    signal.signal(s, on_signal)


def write(s):
    sys.stdout.buffer.write(s.encode("utf-8", "replace"))
    sys.stdout.buffer.flush()


def show(first):
    global frame
    size = os.get_terminal_size(sys.stdout.fileno())
    w, h = max(20, size.columns - 1), max(2, size.lines)
    head = header(w)
    new = starting(w, h) if first else (head + (draw(w, h - len(head)) if h > len(head) else []))[:h]
    if new != frame:
        frame = new
        write("\033[H" + "\n".join(x + "\033[K" for x in frame) + "\033[J")


def run():
    global stamp
    begun, drawn, first = time.time(), 0, True
    while not quit_by:
        now = time.time()
        for c in everything:
            if not c.proc and now >= c.started + c.every and (live or not c.done):
                c.start()
        busy = [c for c in everything if c.proc]
        if not live and not busy:
            return
        due = min((c.started + c.every - now for c in everything if not c.proc), default=1) if live else 1
        # With pipes open, output wakes us; the short wait is for exits and timeouts.
        for key, _ in sel.select(0.05 if busy else max(0, min(due, 1))):
            if key.data:
                key.data[0].read(key.data[1])
            else:
                os.read(wake_r, 512)
        if any([c.poll() for c in busy]):
            stamp = time.time()
        if live and time.time() - drawn > 0.1:
            first = first and not all(c.done for c in everything) and time.time() - begun < 3
            show(first)
            drawn = time.time()


try:
    if live:
        write("\033[?1049h\033[?25l\033[2J")
    elif sys.stderr.isatty():
        sys.stderr.write(f"{name}: running {len(checks)} checks...\r")
        sys.stderr.flush()
    run()
finally:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        left = [c for c in everything if c.proc]
        for c in left:
            c.kill(sig)
        end = time.time() + 0.5
        while sig == signal.SIGTERM and time.time() < end and any(c.proc.poll() is None for c in left):
            time.sleep(0.02)
    if live:                           # leave the last screen behind in the terminal
        write("\033[?25h\033[?1049l" + "".join(x + "\n" for x in frame or []))
    elif sys.stderr.isatty():
        sys.stderr.write("\033[K")
if quit_by:
    sys.exit(0 if live and quit_by == signal.SIGINT else 128 + quit_by)
for line in header(10_000):
    write(line + "\n")
for c in checks:
    write("\n" + "".join(paint(style, s) + "\n" for style, s in c.section(100)))
sys.exit(any(c.bad for c in checks))
PYTHON
  exec python3 -I -c "$prog" "$BASH" "$0" "$NAME" "$EXPECT" "$INTERVAL" "$TIMEOUT" "$once" "$FULL" "${args[@]}"
}
main "$@"; exit
