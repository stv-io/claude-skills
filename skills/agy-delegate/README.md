# agy-delegate

**Hand a self-contained task to a Gemini agent from Claude Code, through `agy` (Google's Antigravity CLI). Claude writes the brief, `agy` does the work, and Claude checks the diff before telling you it's done.**

A small wrapper script runs `agy` headless and judges the result. It's needed because `agy` can exit 0 with status `SUCCESS` when an action was denied and the answer is empty.

> [!WARNING]
> `agy` runs with `--dangerously-skip-permissions`, so it runs commands without asking you. Its terminal sandbox is on by default, and edits must happen in a separate git worktree, but a worktree is not a security boundary. Use it on repos and tasks you'd trust an agent with. Everything `agy` reads goes to Google.

## Install

```bash
npx skills add stv-io/claude-skills --skill agy-delegate -g
```

## What you need

- **[agy](https://antigravity.google/docs/cli/install)**, signed in. Check: `agy models`.
- **bash**, **git** and **jq**. Check: `jq --version`.

**If `agy` uses a Gemini API key that your shell sets in a function or alias**, scripts won't see it. Put the key, or a line that loads it, in `~/.config/agy-delegate/env` (another path: set `AGY_DELEGATE_ENV`). The script sources that file for `agy` only, when `GEMINI_API_KEY` isn't already set, and never prints it:

```bash
GEMINI_API_KEY=...
```

Then `chmod 600 ~/.config/agy-delegate/env`.

## Use it

*"Delegate this to agy"*, *"have Antigravity research how X works"*, or `/agy-delegate` and the task.

Claude runs the script for you. By hand, from the directory `agy` should work in:

```bash
~/.claude/skills/agy-delegate/bin/agy-delegate --type research --brief brief.md --out /tmp/agy-1
```

| Option | |
|---|---|
| `--type research` | Plan mode. Flags the run if the working tree changed. |
| `--type edit` | Edits files. Refuses to run in a main checkout; use `git worktree add` first. |
| `--brief FILE` | The task. `agy` sees nothing of your Claude conversation. |
| `--out DIR` | Where `result.json` and `stderr.log` go. A new folder for each run. |
| `--model M` | Default `gemini-4-argon-medium`. `agy models` lists the rest. |
| `--timeout 20m` | Time limit for the run. |
| `--resume ID` | Continue an earlier conversation, for example to ask for fixes. |
| `--no-sandbox` | Turn off `agy`'s terminal sandbox, when a task's commands fail inside it. |

## What it looks like

```text
Fixed the divisor in calc.py from len(xs) - 1 to len(xs). Ran 1 test: OK

--- gemini-4-argon-medium | conversation a3815093-… | 27s | 20181 in / 639 out
```

When the result can't be trusted it exits 5 and says why:

```text
agy-delegate: NEEDS ATTENTION: denied: Bash; empty answer
```

## What it touches

- **Writes** the `--out` folder. `agy` edits files in the worktree, and can run any command its sandbox allows.
- **Network:** `agy` sends the brief and whatever it reads to Google. Usage is billed to your `agy` account or API key.

## Limits

- Tested on macOS with agy 1.5.28, on small tasks.
- The research check sees only changes git can see, and not edits to files that were already untracked.

## Alternatives

[delegate-skills](https://github.com/amElnagdy/delegate-skills) covers about twenty agent CLIs with the same brief, run and review loop. [agy-staff](https://github.com/keli-wen/agy-staff) is a fuller `agy` plugin with roles and background jobs. This one is a single short script.

## Update or remove

```bash
npx skills update agy-delegate -g
npx skills remove agy-delegate -g
```
