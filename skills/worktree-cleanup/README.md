# worktree-cleanup

**Git worktrees pile up. Claude lists which ones are safe to remove and why, checked against the remote and merged PRs, and removes only the ones you name.**

Every agent session in its own worktree leaves a folder behind, often with its own `node_modules` or `.terraform`. Deleting them by hand goes wrong in three ways: losing commits that were never pushed, losing ignored files such as a `.env` or a Terraform state that exist only there, and pulling a folder out from under a running process. This skill checks all three for every worktree under a folder, then removes the approved ones with `git worktree remove`, never by force, and keeps the branches.

## Install

```bash
npx skills add stv-io/claude-skills --skill worktree-cleanup -g
```

## What you need

- **Python 3.9+.** Check: `python3 --version`.
- **git 2.38+**, for `git merge-tree --write-tree`. Check: `git --version`.
- **lsof**, to see which processes are inside a worktree. It comes with macOS and most Linux systems.
- **Optional:** `gh`, `glab` or `bkt`, signed in, for each branch's PR state. Without them it still detects most squash merges, by checking whether merging the branch would change the default branch.

## Use it

*"Clean up my worktrees"*, *"which worktrees can I delete?"*, *"stale worktrees"*, or `/worktree-cleanup`. Claude scans, reports, and asks before removing anything. The script also runs on its own:

```bash
bin/worktree-cleanup scan ~/code              # read-only; writes report.md and report.json
bin/worktree-cleanup scan --sort used ~/code  # longest unused first
bin/worktree-cleanup remove --dry-run PATH
bin/worktree-cleanup remove PATH
```

| Verdict | Meaning |
|---|---|
| gone | The folder no longer exists, only git's record of it |
| safe | Clean, idle, no process inside, no ignored file that exists only there, and every commit merged or on the remote |
| look | Something exists only there or only on this machine, or a check could not run |
| keep | Uncommitted changes, in use, locked, mid-rebase, used recently, or commits no branch holds |

Idle means 14+ days (`--days`), or 2+ once the work is merged (`--done-days`).

## What it checks

- **Commits:** merged into the default branch, squash-merged, or on the remote. It asks the remote directly (`ls-remote`), because a local tracking ref can outlive a deleted branch.
- **Files:** uncommitted changes, edits hidden from `git status` (`skip-worktree`, `assume-unchanged`), and ignored files that exist only there. `git worktree remove` deletes ignored files without a word, so a `.env` that differs from the main checkout's, or a Terraform state file, stops a worktree being called safe. Rebuildable folders such as `node_modules` don't.
- **Use:** processes whose working directory is inside, locks, unfinished rebases, recent commits or checkouts, and recent Claude Code sessions.

## What it touches

- **Reads** the git repos and worktrees under the folders you scan, the process list (`lsof`), and the names and dates of Claude Code session files under `~/.claude*/projects/`.
- **Writes** `report.md` and `report.json` to `~/.local/state/worktree-cleanup/` (or `$XDG_STATE_HOME`; `--out` to change it). `remove` also appends to `removed.jsonl` there, with a `restore` command for each worktree, and copies tool settings files (`.claude/settings.local.json`, `.conductor/settings.local.toml`) to `backup/` before removing.
- **Deletes** only the worktrees you name, with `git worktree remove`, after checking each again. Never `--force`, `git worktree prune` or `rm`. Branches stay.
- **Network:** `git ls-remote` against each repo's remote, and `gh`, `glab` or `bkt` for PR state when installed. `--offline` skips both.

## Limits

- It doesn't fetch, so a merge your clone hasn't seen shows up only through the PR state.
- A worktree's own reflog goes when it's removed. Commits you had already reset away there become harder to find.
- A program that has files open but was started elsewhere, such as an editor, isn't noticed.
- Worktrees of bare repos not stored in a `.git` folder aren't found.
- Free space can rise by less than the sizes listed, or only a day later: cloned files share blocks, and local snapshots hold deleted files.

## Tests

```bash
cd skills/worktree-cleanup/tests
uv run --no-project --with pytest pytest -q
```

Each test builds a throwaway repo with a local bare remote.

## Update or remove

```bash
npx skills update worktree-cleanup -g
npx skills remove worktree-cleanup -g    # reports and logs under ~/.local/state/worktree-cleanup stay until you delete them
```
