---
name: step-by-step
description: Drive a task that must happen in order (a migration, a rollout, a cutover, a runbook, an upgrade) one step at a time. Claude proposes each step and stops for approval. Then it either runs the step itself or hands the user the exact command and follows the output. After every step it prints a readout of what happened and what's next, and it can mirror the run into a tracker-page. Use for "/step-by-step", "step by step", "one step at a time", "walk me through it and wait for me", "run this runbook", "drive this migration", "stop after each step", or any sequence where order matters and each step needs a go.
---

# step-by-step

Some work only goes right in order, with a person saying "go" between steps: a database cutover, a cluster upgrade, rotating a credential across services, a runbook. This skill keeps that order and that pause. **One step is proposed, approved, run and checked before the next one is proposed.** Every change of state is printed as a readout, so the user always sees what just happened and what comes next.

State lives in a file, not in the chat, so the run survives a compacted context, a new session or a handover. `S=<this skill's folder>/scripts` (`~/.claude/skills/step-by-step` for a global install, `.claude/skills/step-by-step` in a project). Python 3.9+, stdlib only.

## 1. Write the plan

Agree the steps with the user before anything runs. Then put the plan in a folder inside the project (for example `<repo>/runs/<date>-<slug>/`), or in the scratchpad when the task belongs to no repo:

```bash
python3 $S/steps.py init <dir> --title "Upgrade staging to 1.36" --cwd <where commands run> [--tracker]
python3 $S/steps.py add  <dir> --title "Check cluster access"  --run "kubectl get nodes" --readonly
python3 $S/steps.py add  <dir> --title "Apply the upgrade"     --run "terragrunt apply" \
        --changes "control plane goes to 1.36; ~10 min API blips" --undo "cannot be undone; restore is the DR path" \
        --check "kubectl version -o json | jq -e '.serverVersion.minor==\"36\"'"
python3 $S/steps.py add  <dir> --title "Log in to the prod account" --handoff "aws sso login --sso-session prod"
python3 $S/steps.py add  <dir> --title "Tell the on-call channel"   --manual "post the notice in #ops"
```

There are three kinds of step:

| Kind | Who does it | Use it for |
|---|---|---|
| `--run CMD` | Claude, after the user's go | anything Claude's shell can do |
| `--handoff CMD` | the user, as `! CMD` in the prompt | sudo, interactive logins, anything a permission rule or the user keeps away from Claude |
| `--manual TEXT` | the user, outside the terminal | a click in a console, a message to send, a call to make |

For every step that changes something, fill `--changes` and `--undo` in plain words. Add a `--check` wherever one command can show the step worked. A step with a check is only done when the check passes. Mark `--readonly` only for steps that really change nothing.

Show the user the plan (`steps.py status <dir>`) and get it agreed before step 1.

**Tracker page (optional).** With `--tracker`, the same folder is also a [tracker-page](../tracker-page) and every step is mirrored as an item. A waiting step shows as a decision, a failed one as blocked. Start `tracker.py serve <dir>` in the background, give the user the URL, and follow tracker-page's rules for comments (`tracker.py feedback <dir>` before each step). Without `--tracker`, the readout in the chat and `<dir>/READOUT.md` are the whole record. In a Rex terminal you can also show the step list in `rexpad`.

## 2. The loop: one step at a time

For each step:

1. **Propose:** `steps.py next <dir>`. It marks the step as waiting and prints the readout and the step card (action, changes, undo, check). Show the card to the user and **stop. End the turn.** If the step has a preflight worth running (is the thing already in that state? is anyone else mid-change?), run it as its own `--readonly` step first.
2. **Wait for a go that names this step.** "Yes", "go", "run it" in reply to this card count. Approval of the plan, of an earlier step, or of the wording doesn't count. A `--readonly` step may run without asking, if the user said read-only steps can go ahead without a stop.
3. **Act**, by the step's kind:
   - `run`: `steps.py run <dir> N --approved "<the user's words>"`. It runs the command in `--cwd`, saves the full output to `reports/`, runs the check, and marks the step done or failed. For a command that may take longer than the shell tool's timeout, run it in the background and wait for it to finish.
   - `handoff`: `steps.py record <dir> N --result handed-off`, then give the user the exact line to type: `! <command>`. When the output lands in the conversation, read it. Then run the check yourself if there is one. Save what they ran with `--output <file>` if it matters, and record `--result done` or `--result failed` with a note that quotes the evidence.
   - `manual`: tell the user what to do and how you'll confirm it. When they say it's done, check what can be checked and record the result.
4. **Read out.** Every `steps.py` command prints the readout. Pass it on in short form: what ran, the evidence (exit code, check, the lines that matter, a link to the report), and the next step. Then go back to 1.

The readout looks like this:

```markdown
## Upgrade staging to 1.36: 2 of 4 done

✅ 1. Check cluster access: exit 0, no check
✅ 2. Apply the upgrade: check passed
▶ 3. Log in to the prod account (waiting for your go)
· 4. Tell the on-call channel

**Just happened** (2026-12-21 15:53:54 UTC): Step 3 proposed: Log in to the prod account

**Now:** step 3, Log in to the prod account: you run `! aws sso login --sso-session prod`.
```

## 3. When a step goes wrong

- **It failed** (non-zero exit or a failed check): it stays `failed`, and `next` refuses to move past it. Show the end of the report and say what you think happened. Offer: retry (`run` again after a fresh go), add a fix step before it (`add --at N`), or skip it (`skip N --reason`). The user chooses. Never carry on past a failure on your own.
- **The plan was wrong:** insert steps with `add --at N` (only at or after the current step, and never ahead of one that is running or handed off; history stays put) and say so in the readout. Skip a step only with a reason the user gave or agreed to.
- **A command is denied** by a permission rule or needs sudo: don't find another way to run it. Turn it into a handoff, give the `! …` line, and let the user decide.
- **The user steers mid-run** (a chat message, a tracker comment): act on it before the next step, and record it with `steps.py note`.

## 4. Pausing and finishing

- **Pause:** the run is already saved. Tell the user how to pick it up: `steps.py status <dir>` in any session, then carry on from the current step.
- **Finish:** when `status` says every step is done or skipped, give a short summary: each step, its result and evidence, anything skipped and why, follow-ups. Point at `READOUT.md` and `reports/`.

## Rules

- **One step in flight.** Never propose step N+1 before step N is done, skipped or recorded. Never run two steps on one approval unless the user approves them as a named batch ("run 4 and 5").
- **Approval is per step and per run.** A go in one run doesn't carry over to the next run, or to a retry after a failure.
- **Evidence, not assumption.** A step is done when its exit code and check say so, or when the user's output shows it. If you couldn't verify it, the note says "not verified".
- **The log is append-only** and stamped by the system clock in UTC. Write times in chat in the user's preferred format and timezone. Fix a mistake by adding a note, never by editing `steps.json` by hand.
- **Secrets stay out of the record.** Reports keep whatever the command printed. Don't run steps that print secret values; redirect them, or have the check test for presence only.
