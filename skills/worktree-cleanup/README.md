# worktree-cleanup

Lists the git worktrees that are safe to remove, and removes the ones you name.

```bash
bin/worktree-cleanup scan ~/code              # read-only; writes report.md and report.json
bin/worktree-cleanup scan --sort used ~/code  # longest unused first
bin/worktree-cleanup remove --dry-run PATH
bin/worktree-cleanup remove PATH
```

Needs Python 3, git 2.38+ and `lsof`. With `gh`, `glab` or `bkt` signed in, it also uses the state of each branch's PR. Without them it still detects most squash merges, by checking whether merging the branch would change the default branch.

## What it checks

- **Commits:** merged into the default branch, squash-merged, or on the remote. It asks the remote directly (`ls-remote`), because a local tracking ref can outlive a deleted branch.
- **Files:** uncommitted changes, and ignored files that exist only there. `git worktree remove` deletes ignored files without a word, so a `.env` that differs from the main checkout's, or a Terraform state file, stops a worktree being called safe. Rebuildable folders such as `node_modules` don't.
- **Use:** processes whose working directory is inside, locks, unfinished rebases, recent commits or checkouts, and recent Claude Code sessions.

## Limits

- It doesn't fetch, so a merge your clone hasn't seen shows up only through the PR state.
- A worktree's own reflog goes when it's removed. Commits you had already reset away there become harder to find.
- A program that has files open but was started elsewhere, such as an editor, isn't noticed.
- Worktrees of bare repos not stored in a `.git` folder aren't found.

## Tests

```bash
cd skills/worktree-cleanup/tests
uv run --no-project --with pytest pytest -q
```

Each test builds a throwaway repo with a local bare remote.
