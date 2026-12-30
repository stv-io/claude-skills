---
name: watch-script
description: Write one read-only bash script that runs every monitoring command for a task and redraws them on one screen, so the user watches a rollout, deploy, migration or server themselves with a single command. Works for anything with a command line - Kubernetes, CI/CD, cloud services, databases, hosts, HTTP endpoints. Use for "/watch-script", "give me the commands to watch this myself", "a script to monitor the deploy", "one command to watch everything", "let me keep an eye on it", "add the PDBs to my watch script". Not for Claude watching something in the background, and not for a page of task status (tracker-page).
---

# watch-script

The user is running a change and wants to see its effect with their own eyes. Don't hand over five
`watch` commands for five terminals. Write one script, prove that it works, hand over one line.

`template.sh` in this skill's folder does the running and drawing: checks in parallel, a timeout
for each, a layout that fits the window, `--once`, `--only`, `--help`. You fill in its top part and
nothing else. It needs bash 3.2 or later and Python 3.9 or later, on macOS or Linux.

## Steps

1. **Settle what to watch and with which access,** from the user's words and the task in progress.
   Think about what would show that the change works, what would show that it is going wrong, and
   what must not change. If the subject or the access is unclear, ask both in one go. Don't ask
   what the session already answers.
2. **Pick the file.** The task's own notes or runbook folder if it has one, otherwise
   `~/.claude/watch/<name>.sh`. Name it after the task: `green-rollout.sh`. Never commit it unasked:
   it can hold cluster, account and host names.
3. **Copy the template and fill in the part between "fill in" and "do not edit".** Leave the rest
   byte for byte as it is. `chmod +x` the result.
4. **Run `<script> --once`** and read all of it. Fix each check that fails, and each that is empty
   when it shouldn't be. Run `--once --only NAME` for a check that behaves differently under `$FULL`.
   If something can't be verified (an expired login, a VPN that is down), say so and give the user
   the command that fixes it. Don't log in for them.
5. **Hand over:** the command by itself in a code block, one line per check saying what to look for,
   and what you couldn't verify. Don't start the loop, and don't open a pane or terminal, unless
   asked.
6. **Later changes** ("add the PDBs") go in the same file, then `--once` again. The user restarts
   the script to get them.

## Filling it in

```bash
NAME="green-rollout"
ABOUT="watches the pods, nodes and pipeline of the green rollout"
ACCESS="your shell's current kubectl context"
EXPECT="context: prod"
INTERVAL=10
TIMEOUT=15

credentials() { :; }
target() { echo "context: $(kubectl config current-context)"; }

check pods "Pods not Running or restarted (empty = good)"
pods() { kubectl -n web get pods --no-headers | awk '$3!="Running" || $4!=0'; }

check deploys "Deployments not fully ready"
deploys() {
  kubectl -n web get deploy --no-headers | awk -v full="$FULL" '
    { split($2, r, "/"); if (r[1] == r[2]) ok++; if (full || r[1] != r[2]) print }
    END { print ok+0 " of " NR " ready" }'
}

check events "Last events" end
events() { kubectl -n web get events --sort-by=.lastTimestamp | tail -10; }
```

Rules for the checks:

1. **Read-only.** Get, list, describe, read logs. Nothing that changes state, and nothing that
   prints a secret (`get secret -o yaml`, `env`, a config file with a password in it).
2. **The title says what good looks like:** "expect 5", "empty = good", "should stay at 0".
3. **Long lists become a count plus the rows that need attention.** Print every row when `$FULL` is
   1, which is how `--only` runs a check. If the user wants all rows all the time, do that.
4. **Never hide an error.** No `2>/dev/null`, no `|| true`, no `2>&1 | filter`. The template shows
   stderr and counts failures. Filter with `awk`, not `grep`: `grep` exits 1 when nothing matches,
   which counts as a failure. Join commands with `&&`, so an early failure isn't lost.
5. **Nothing that runs forever or asks a question.** `logs -f` becomes `logs --since=1m --tail=10`,
   `get -w` becomes `get`, `top` becomes `top -b -n1` (Linux) or `top -l1` (macOS), ssh gets
   `-o BatchMode=yes`. To follow a log live, give the user that command separately.
6. **No dependence on the current folder.** Use full paths, `gh -R owner/repo`, `git -C dir`.
7. **A check's name must differ from every command it runs.** `df() { df -h; }` calls itself.
8. **Choose the interval by what it costs.** 10 s suits most APIs. Go to 30 or 60 for slow,
   rate-limited or billed ones (`gh`, AWS). Under 1 s only for local, cheap commands. Each check has its own
   timer, and one that takes longer than the interval starts again as soon as it ends.
9. **`end` as the third argument** for logs and events, so the newest rows survive when the section
   is cut.

## Access

| Option | When | In the script |
|---|---|---|
| **The shell's current access** (default) | kubie, `aws sso login`, an exported `AWS_PROFILE` | `credentials() { :; }` |
| **Pinned** | the script must only ever look at one place, or shows two side by side | `credentials() { KUBECONFIG=~/.kube/prod.yaml; AWS_PROFILE=prod; }`, or `--context` in each check |
| **Something must be up first** | a tunnel, a VPN, a login | `credentials()` tests for it, prints the command to run and returns 1 |

Take what the user said, then what the session has been using, then the default. Ask when the task
touches more than one cluster or account and it isn't clear which one is meant. Use the same option in every check,
say it in `ACCESS`, and never put a password or token in the file.

`target()` prints where the script is looking and `EXPECT` is what it should print. When they
differ, the header turns red: that's what protects someone who starts it from the wrong shell. Fill in
`EXPECT` whenever the right target is known.

## Starting points

Nothing in the template is about Kubernetes. Go beyond this table as the task needs.

| Task | Checks | `target()` |
|---|---|---|
| Kubernetes rollout | unhealthy pods, deployments not ready, node count, warning events | current context |
| CI/CD release | pipeline state, Argo CD sync and health, the version the health endpoint reports | repo or environment |
| AWS change | service or broker status, alarms in ALARM, target group health | account from `aws sts get-caller-identity` |
| Database migration | replication lag, queries running over a minute, row counts | host and database |
| Server or long local job | disk, memory, service state, last log lines, whether a port answers | hostname |
| Web endpoint | status code and time, certificate expiry, DNS answer | URL |
