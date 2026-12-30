---
name: prove-it
description: Verify a change end to end, the way a user of it would, and report evidence for each claim, including what could not be proven. Runs only when the user invokes it with "/prove-it" or asks in the prompt to "prove" a change works. Recipes for Terraform/Terragrunt and Helm/ArgoCD; general rules for anything else.
disable-model-invocation: true
---

# prove-it

Show that a change does what it claims by using it, not by reading it. The result for each claim is **proven**, **failed** or **not proven**. "Not proven" with a reason is a good result; a guess reported as proof is the one bad one.

**Run it only when asked.** The target is the current branch against its base, unless the user names a PR, commit range or folder.

The mechanical parts go through `bin/prove-it` in this skill's folder (`P=<this skill's folder>/bin/prove-it`; Python 3.9+, stdlib only): setting up the run, comparing Terraform plans, a `kind` cluster that can't touch real clusters, recording results, writing the report, and cleaning up. The judgement stays with you.

## Rules

- **Nothing changes in a cloud account or a shared cluster.** No `apply`, `destroy`, `import`, `state` writes, `helm upgrade` or `argocd sync` there. Reads that need customer credentials: say which account and ask first.
- **Don't edit the product to make it testable** without asking. Test hooks in product code are the user's decision.
- **Don't weaken a check so it passes.** If a check was wrong, say so in the report and show the corrected one.
- **No secrets in evidence.** Plans, state, rendered manifests and screenshots can hold them. Read what you save, and mask it.
- **Stop what you started, and only that.**
- **Don't commit, push or post.** Show the diff and let the user decide.

## Steps

1. **Claims.** `$P start [BASE]` first: it makes the run folder and a detached worktree at the merge base, and prints both paths. Then read the diff, the commits, and the ticket or PR if there is one. Write 1–5 claims, each as something a user of the change would notice, and next to each, what would disprove it. Include what must *not* change. If the intent is unclear, ask before building anything. Record each one: `$P claim "<claim>" --disproof "<what would disprove it>"`.
2. **Way to run it.** Look in `AGENTS.md`, `CLAUDE.md`, the README, CI config and scripts first, and use what's there. Build only what's missing, as small as possible.
3. **Base first.** Run each check in the base worktree, without the change. It should fail or show the old behaviour. A check that gives the same answer on both sides proves nothing; fix it or mark the claim not proven.
4. **Then the change.** Same commands, same inputs. Say whether uncommitted edits were included.
5. **Try to break it.** At least one bad input, edge case or second run per claim.
6. **Report.** Save output under the run folder's `evidence/` (it lives in `.git/prove-it/`, where it can't be committed by accident). Record each claim:
   `$P record N --result proven|failed|not-proven|plan-checked --base "<without>" --change "<with>" --command "<cmd>" --evidence <file> --broke "<what you tried>"`.
   It refuses `proven` when both sides read the same or there is no evidence, `not-proven` without `--why`, and `plan-checked` without `--base` and `--change`. Add `$P not-covered "…"` for every gap and `$P left "…"` for anything you leave behind. Then `$P report` writes `report.md` in the shape of [`report-template.md`](report-template.md); fill in its one-sentence verdict, and give the user the results table in the chat, failures first. It exits 1 while a claim has no result or "Not covered" is empty.
7. **Keep what's reusable.** If you worked out how to start or check something and it isn't written down, propose a short `AGENTS.md` section: start, check, stop. Show the diff.
8. **Clean up:** `$P finish` removes the base worktree, the `kind` clusters this run started and any plan files in the run folder, and lists plan files it finds in the repo. Stop any other containers and servers you started yourself.

## What counts as evidence

| Change | Evidence | Not enough alone |
|---|---|---|
| Terraform, Terragrunt | Base plan compared with the change's plan. Read [references/terraform.md](references/terraform.md) | `validate` passes |
| Helm, ArgoCD, Kubernetes | Rendered diff, then running in a local `kind` cluster. Read [references/helm.md](references/helm.md) | The template renders |
| API or service | Real requests to a running instance, and what it stored | Unit tests |
| CLI or script | Real runs, with output and exit codes | `--help` works |
| Web UI | A browser doing the task, with screenshots | The page loads |
| CI pipeline | A real run on a branch, started by the user | YAML lint |

Existing tests are worth running, and worth reporting as tests. They don't replace using the change.

## Choosing the result

- **Proven:** the check gave a different, correct answer with the change than without it, and you saved the output.
- **Failed:** the change did something other than the claim. Stop and report it; fix it only if asked.
- **Not proven:** you couldn't run it, the check can't tell the two sides apart, or it only holds somewhere you can't reach.
- **Plan checked, not applied:** the most a Terraform claim can get.
