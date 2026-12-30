# Terraform, OpenTofu and Terragrunt

The best available result is **plan checked, not applied**. `tf` below is whichever of `terraform`, `tofu` or `terragrunt` the repo uses, at the version it pins.

## Before planning

- **Account:** find which account and state the folder uses. Tell the user and get a yes before planning with customer credentials.
- **Backend exists?** Never let a tool create one: no `--backend-bootstrap`, and note that old Terragrunt versions create a missing state bucket by themselves.
- **Plans run code.** `external` data sources, Terragrunt hooks and `run_cmd` execute during a plan. Read them first.

## Compare two plans

A plan of the change alone also shows drift that was already there. Plan the same folder from the base worktree and from the change, close together in time. `$RUN` is the run folder `$P start` printed:

```bash
tf init -input=false -lockfile=readonly
tf plan -input=false -lock=false -out="$RUN/plan.bin" -detailed-exitcode   # 0 no changes, 2 changes, 1 error
tf show -json "$RUN/plan.bin" | $P tf-actions - > "$RUN/evidence/base-actions.txt"   # then change-actions.txt from the change
rm "$RUN/plan.bin"
$P tf-compare "$RUN/evidence/base-actions.txt" "$RUN/evidence/change-actions.txt"
```

`tf-actions` reads the plan JSON on stdin, so the JSON is never written to disk. The binary plan does touch the disk, briefly and only in the run folder; the full path matters, because Terragrunt puts a relative `-out` inside `.terragrunt-cache`. `tf-actions` prints one sorted `action address` line per change (`replace` for delete-and-create) with changed outputs as `output.NAME`, and the counts on stderr. `tf-compare` lists what only one side does and flags each `delete` or `replace` the change adds; "identical" means the plan doesn't show the claim.

- `-lock=false` keeps a read-only check from blocking someone's real run. If an apply is in progress, the plan isn't reliable: wait.
- With Terragrunt, plan the units the diff touches **and** the ones that depend on them. Mock outputs make a dependent plan unreliable; say so.
- For a shared module with no state of its own, plan a caller pinned to the local copy.
- The same action on both sides can still differ inside. For resources the change touches, compare `.change.after` too.

## What to check

- Every action the change adds is one the claim explains.
- **No unexpected `delete` or `delete/create`.** Read `replace_paths` to see what forces a replacement.
- Moves and renames show no action at all. If they do, a `moved` block is missing.
- `after_unknown` values are unknown until apply. List them under Not covered.

## Try to break it

- Set a variable to a value its `validation` should reject.
- Plan a second environment that uses the same module. It should show only what was intended there.

## What a plan can't show

IAM permissions at apply time, quotas, name clashes, API-side validation, timing, and whether the resource works. List the relevant ones under Not covered.

`plan.bin` and its JSON hold secrets in plain text, even values marked sensitive. Save only the actions files as evidence and delete the plan; `$P finish` deletes any left in the run folder and lists those it finds in the repo.
