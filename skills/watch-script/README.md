# watch-script

You're rolling something out and want to watch it yourself, without running ten commands in ten terminals. Tell Claude what to watch, and it writes one read-only bash script, checks that every command in it works, and gives you one line to run.

```text
green-rollout · 08:31:10 UTC · every 10s · context: prod
1 FAILED: apps
== Nodes (expect 5) ======================== 0.8s   == Argo CD apps ========================= FAILED
ip-10-0-1-12   Ready   web   m6i.xlarge             error: You must be logged in to the server
...
== Pods not Running (empty = good) ========= 0.6s   == Deployments not fully ready =========== 0.7s
(empty)                                             17 of 17 ready
== Last events ================================================================================ 0.9s
2m34s   Normal    ScalingReplicaSet   deployment/web   Scaled up replica set web-86dc696c9d from 2 to 3
```

It isn't tied to Kubernetes: a check is any command, so it works as well for a pipeline, a database, a server or a URL.

- **It fits the window.** Narrow sections go side by side, wide ones below. What doesn't fit is cut, longest section first, and says so: `… 12 more (--only apps)`. Resizing redraws it.
- **Errors aren't mistaken for "nothing to report".** An expired login shows as `FAILED` with its message, and is counted at the top.
- **One slow command doesn't hold up the rest.** Checks run in parallel, each on its own timer and with its own timeout.
- **You see at once that it's working.** The first screen lists the checks and ticks them off as they answer.
- **It says where it's looking.** The header shows the cluster, account or host, in red if it isn't the one the script was written for.

## Install

```bash
npx skills add stv-io/claude-skills --skill watch-script -g
```

## What you need

- **Python 3.9 or later** (the system one on macOS is enough). Nothing to `pip install`.
- **bash 3.2 or later** (macOS's own is fine), on macOS or Linux.
- Whatever the checks call: `kubectl`, `gh`, `aws`, `psql`, `ssh`...

## Use it

Ask for it: *"give me something to watch this rollout myself"*, *"one command to monitor the migration"*, or `/watch-script` followed by what you want to see. Claude writes the script, runs it once to check it, and gives you the command:

```bash
green-rollout.sh                # redraw every 10 s until Ctrl-C
green-rollout.sh 0.5            # twice a second
green-rollout.sh --only pods    # one check, every row
green-rollout.sh --once         # one snapshot, uncut; exit code 1 if a check failed
green-rollout.sh --help         # what this script watches, and examples
```

To change it, tell Claude ("add the PDBs") or edit it: the checks are plain bash functions at the top. The rest is [template.sh](template.sh), the same in every script. A script is one file and doesn't need the skill to run, so you can send it to a colleague or keep it in a runbook.

## What it touches

- **Writes** the script, in the task's notes folder or `~/.claude/watch/`. It can hold cluster, account and host names, so Claude doesn't commit it unasked.
- **Runs** the checks once while testing. Claude writes only commands that read; `--list` shows them all.
- **Network:** only what the checks themselves call.

## Limits

- It doesn't highlight what changed since the last refresh, send alerts, or keep a history.
- It shows, it doesn't scroll: for a section that was cut, use `--only NAME`, or `--once` for everything.
- Commands that never end (`logs -f`) can't be a check. Claude uses the last lines instead.

## Why not an existing tool?

- **`watch`, [viddy](https://github.com/sachaos/viddy), [hwatch](https://github.com/blacknon/hwatch)** repeat one command. You can still use them: `watch -n 5 green-rollout.sh --once`.
- **[WTF](https://github.com/wtfutil/wtf)** (Go) is the closest maintained match: a dashboard with a widget that runs commands. You place each widget on a grid by hand, a command that hangs isn't stopped, and by default an error shows as `exit status 1` without its message. It's a good choice for a permanent dashboard.
- **[Sampler](https://github.com/sqshq/sampler)** (Go) draws charts from commands, set up in YAML. Its last release was in 2019.
- **tmux or [Zellij](https://github.com/zellij-org/zellij)** with one `watch` per pane works well for two or three checks.

## Update or remove

```bash
npx skills update watch-script -g
npx skills remove watch-script -g     # scripts it wrote stay until you delete them
```

## Tests

```bash
cd skills/watch-script/tests
uv run --no-project --with pytest pytest -q
```

They fill the template with fake checks (failing, hanging, very long) and run it, both piped and in pseudo-terminals of several sizes.
