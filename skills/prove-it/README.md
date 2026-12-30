# prove-it

Run `/prove-it` on a branch before it goes to review. Claude lists what the change claims, uses it the way a user would, with and without the change, and reports each claim as proven, failed or not proven, with the command and output.

- **Runs only when you invoke it.** It can take a while.
- **Never applies Terraform** or touches a shared cluster. Terraform claims end at "plan checked, not applied"; Helm charts run in a local `kind` cluster with its own kubeconfig.
- **Always checks the base branch too,** so a check that would pass anyway gets caught.
- **Says what it didn't cover.**

It's new: the script is tested on throwaway repos, but the whole skill hasn't yet been used on a real Terraform or Helm change.

## Install

```bash
npx skills add stv-io/claude-skills --skill prove-it -g
```

## What you need

Git and Python 3.9+, plus whatever the change uses: `terraform`, `tofu` or `terragrunt`; `helm`, `kubectl`, `kind` and Docker.

## The script

`bin/prove-it` does the mechanical part, so the rules hold every time:

| Command | Does |
|---|---|
| `start [BASE]` | run folder in `.git/prove-it/`, base worktree at the merge base |
| `claim` · `record` · `not-covered` · `left` | keep the claims and results; `record` refuses "proven" when both sides gave the same answer or there's no evidence |
| `report` | writes `report.md`, failures first; exits 1 while a claim is open or "Not covered" is empty |
| `tf-actions` · `tf-compare` | plan-vs-plan from `tf show -json` on stdin, without writing the plan JSON to disk, and every added delete or replace flagged |
| `kind up` · `kind down` | a local cluster with its own kubeconfig in the run folder; refuses an existing name; never starts Docker |
| `finish` | removes the base worktree, the clusters it started and plan files in the run folder; exits 1 if a cluster couldn't be deleted |

Reports go to `prove-it/` inside the repo's git folder, so they're never committed. In a linked worktree, they go when the worktree does.

It's different from `pre-pr-review`, where you read the diff, and `docs-sweep`, which checks the docs. Neither runs the change.

## Tests

```bash
cd skills/prove-it/tests
uv run --no-project --with pytest pytest -q
```

Each test builds a throwaway git repo. `kind` itself isn't exercised.
