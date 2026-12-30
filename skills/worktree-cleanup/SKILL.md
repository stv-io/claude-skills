---
name: worktree-cleanup
description: Find git worktrees that are safe to remove, across every repo under a folder, and remove the ones the user names. Use for "/worktree-cleanup", "clean up my worktrees", "which worktrees can I delete", "stale worktrees", "prune worktrees", or when worktrees turn out to be what fills a disk. The scan is read-only; nothing is removed without approval.
---

# Worktree cleanup

`W=<this skill's folder>/bin/worktree-cleanup`

## 1. Scan (read-only)

```bash
$W scan              # everything under ~/code; pass other folders to change that
$W scan --sort used  # longest unused first, instead of biggest first
```

It takes about a minute for 200 worktrees. It prints the report and saves `report.md` and `report.json` in `~/.local/state/worktree-cleanup/`. With many worktrees, read the JSON with a short script instead of the whole report.

| Verdict | Meaning |
|---|---|
| gone | The folder no longer exists, only git's record of it |
| safe | Clean, idle, no process inside, no ignored file that exists only there, and every commit merged or on the remote |
| look | Something exists only there or only on this machine, or a check could not run |
| keep | Uncommitted changes, in use, locked, mid-rebase, used recently, or commits no branch holds |

Idle means 14+ days (`--days`), or 2+ once the work is merged (`--done-days`).

## 2. Report

- Lead with the number that are safe and the space they free, then the biggest ones.
- Split **safe** into merged (finished) and pushed but not merged (backed up, maybe still wanted). Link the PRs.
- Name the few **look** items worth the user's time: the large ones, and any holding state files, credentials or unpushed commits. Don't list all of them.
- Repeat any "could not reach remote" warning.
- Folders listed as having no record in their repo can't be checked. Never delete them without asking.
- Say where the full report is.

## 3. Remove, only what the user approved

Ask, naming the group or the paths. Then:

```bash
$W remove --dry-run PATH …
$W remove PATH …
```

- It checks every path again and refuses anything no longer safe. Report refusals; don't work around them, and don't lower `--days` or `--done-days` to get past one.
- `--allow-look` also removes **look** items. Use it only for paths the user approved by name after hearing what would be lost. It never removes **keep** items.
- Never use `git worktree remove --force`, `git worktree prune` or `rm` instead.
- Branches stay. Deleting them is a separate question, so don't offer it as part of this.
- A tool's own settings (`.claude/settings.local.json`, `.conductor/settings.local.toml`) don't block removal. They're copied to `~/.local/state/worktree-cleanup/backup/` first.
- Each removal is logged in `removed.jsonl` with a `restore` command. That brings back the checkout, not ignored files such as `node_modules`.
- Worktrees made by Superset or Conductor may still be listed in that app afterwards.
- Resuming a Claude session that started in a removed worktree needs the folder back. The report says which worktrees have sessions.

Measure free space with `df -k` before and after. Cloned files and local snapshots can make the gain smaller than the sizes listed.
