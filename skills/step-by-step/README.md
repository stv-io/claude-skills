# step-by-step

**For work that has to happen in order: a migration, a rollout, a cutover, a runbook. Claude proposes one step, stops, and waits for your go. Then it runs the step itself or hands you the exact command and follows the output. After every step you get a readout of what happened and what's next.**

Long sequences go wrong when an agent runs ahead: two steps on one "yes", a failed check it reads past, a state you lost track of halfway. This skill keeps a strict loop:

1. **Propose** one step, with what it changes, how to undo it and how it will be checked.
2. **Wait** for a go that names that step.
3. **Act.** Claude runs it, or gives you a `! command` line (sudo, interactive logins, anything Claude shouldn't run) and reads what it printed, or tells you what to do by hand.
4. **Read out** the result, with the exit code, the check, the full output saved to a report, and the next step.

A failed step or check stops the run until you choose: retry, insert a fix step, or skip it with a reason. The plan and its log live in a folder (`steps.json`, `READOUT.md`, `reports/`), so a run survives a compacted context or a new session. With `--tracker`, the same run is shown as a live [tracker-page](../tracker-page), with each waiting step listed as a decision for you.

## Install

```bash
npx skills add stv-io/claude-skills --skill step-by-step -g
# with the optional live page:
npx skills add stv-io/claude-skills --skill step-by-step --skill tracker-page -g
```

## What you need

- **Python 3.9+** and **bash**. Nothing else.
- Optional: [tracker-page](../tracker-page), installed next to this skill, for `--tracker`.

## Use it

*"Walk me through the cutover step by step"*, *"run this runbook, stop after each step"*, *"/step-by-step"*. Claude agrees the steps with you first, writes the plan, then starts the loop.

## What it looks like

The step card Claude stops on:

```markdown
**Step 2: Apply the upgrade**
- Action: Claude runs `terragrunt apply`
- Changes: control plane goes to 1.36; ~10 min API blips
- Undo: cannot be undone; restore is the DR path
- Check after: `kubectl version -o json | jq -e '.serverVersion.minor=="36"'`
```

The readout after each step:

```markdown
## Upgrade staging to 1.36: 2 of 4 done

✅ 1. Check cluster access: exit 0, no check
✅ 2. Apply the upgrade: check passed
▶ 3. Log in to the prod account (waiting for your go)
· 4. Tell the on-call channel

**Just happened** (2026-12-21 15:53:54 UTC): Step 3 proposed: Log in to the prod account

**Now:** step 3, Log in to the prod account: you run `! aws sso login --sso-session prod`.
```

## The script

`scripts/steps.py` keeps the state. Claude drives it, and you can run it yourself too:

| Command | Does |
|---|---|
| `init <dir> --title T [--cwd D] [--tracker]` | start a plan |
| `add <dir> --title T --run/--handoff/--manual … [--check C] [--changes T] [--undo T] [--readonly] [--at N]` | add a step, or insert one at or after the current step |
| `next <dir>` | propose the next step; refuses while a step is failed or in flight |
| `run <dir> N --approved "words"` | run an approved step, save its output, run its check |
| `record <dir> N --result handed-off\|done\|failed [--note T] [--output F]` | for steps you run or do by hand |
| `skip <dir> N --reason T` · `note <dir> N T` · `status <dir>` | the rest |

`run` refuses a step that changes something unless it gets `--approved` with your words. It also refuses a step that wasn't proposed with `next`, that is already running, that isn't the current one, or that is yours to run. `record` keeps the same order, never reopens a finished step, and wants a `--note` with the evidence to call a failed step, or one of Claude's, done. `--out-of-order` lifts the order rule for a step you ask for. Commands run in `bash` with `pipefail`, so a failure early in a pipe counts.

## Tests

```bash
cd skills/step-by-step/tests
uv run --no-project --with pytest pytest -q
```

The tracker test runs against the `tracker-page` skill in this repo.

## Triggers

`/step-by-step`, "step by step", "one step at a time", "walk me through it and wait for me", "run this runbook", "stop after each step".
