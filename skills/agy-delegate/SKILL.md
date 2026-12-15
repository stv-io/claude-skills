---
name: agy-delegate
description: Delegate a self-contained research or coding task to a Gemini agent through agy (Google's Antigravity CLI), then check its work before reporting back. Use for "/agy-delegate", "delegate this to agy", "have agy / Antigravity do this", "hand this to Gemini", "get a Gemini agent to fix / research X". Not for tasks small enough to do directly.
---

# agy-delegate

You write the brief, `agy` does the work, you check it. `bin/agy-delegate` in this skill's directory runs `agy`
headless and exits non-zero when the result can't be trusted.

`agy` runs with `--dangerously-skip-permissions`: it can run any command without asking. Its terminal sandbox stays on
unless you pass `--no-sandbox`.

## When not to use it

Keep the task yourself if it needs this conversation's context, if it touches live systems, or if checking the result
would take as long as doing it. Say so instead of delegating.

## Steps

1. **Settle the task.** You need the goal, the files in scope, what counts as done, and whether it is `research` or
   `edit`. Work these out from the conversation and the repo. Ask only if you can't.
2. **Check what Google will see.** Everything `agy` reads goes to Google. Don't point it at secrets, `.env` files,
   Terraform plans or state. Follow the repo's own confidentiality rules (`AGENTS.md`, `CLAUDE.md`). Ask the user if
   unsure.
3. **Write the brief** to a temporary file. `agy` can't see this conversation, so include:
   - goal and background
   - files in scope, and what to leave alone
   - constraints and conventions
   - what counts as done, with the exact test command
   - what to report back, with `file:line` references
   - "Do not commit, push, deploy or apply anything."
4. **Isolate edits.** Create a worktree with `git worktree add -b <branch> <path>` and run from there. The script
   refuses to edit a main checkout. Follow the repo's branch naming rules.
5. **Run it in the background** from the directory `agy` should work in:
   ```bash
   <skill-dir>/bin/agy-delegate --type edit --brief <brief.md> --out <temp-dir>/agy-1 --model gemini-4-argon-medium
   ```
   - `--type research` uses plan mode, and reports it if the working tree changed.
   - `--timeout` defaults to 20m.
   - `--no-sandbox` is for a task whose commands fail inside the sandbox. Tell the user when you use it.
6. **Deal with exit 5 (needs attention).** The reason is on stderr; details are in `result.json` and `stderr.log`.
   - After a timeout, check `git diff`, because edits may already be there.
   - On repeated 503 "high demand" errors, switch models.
7. **Check the work.** Read the full diff, run the tests yourself, and check claims against the code. For fixes, write a
   follow-up brief and pass `--resume <conversation id>`, the same `--type`, and a new `--out`. After two rounds, finish
   it yourself or tell the user it isn't working.
8. **Report:** what changed, your own assessment, what you rejected and why, the model used, and the worktree path.
   Commit or push only if the user asks. Remove the worktree only once its changes have been taken or the user says to
   drop them.

## Models

| Model | Use for |
|---|---|
| `gemini-4-argon-medium` (default) | Routine, well-specified work |
| `gemini-4-carbon-high` | Long multi-step tasks |
| `gemini-4-neon-high` | Hard debugging and design |
| `gemini-4-hydrogen-medium` | Searches, summaries, mechanical edits |

The suffix sets the effort. `agy models` lists every combination your account offers.
