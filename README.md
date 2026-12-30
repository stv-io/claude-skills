# claude-skills

[![skills.sh](https://skills.sh/b/stv-io/claude-skills)](https://skills.sh/stv-io/claude-skills)

Eighteen Claude Code skills I use every day: a live status page for long agent runs, driving a sequence one approved step at a time, a house style for diagrams, catching up on a session and wrapping it up, reviewing a PR or a batch of Confluence comments before anyone else sees them, handing tasks to a Gemini agent, watching a rollout with one command, and the chores around them. MIT licensed.

## Skills

| Skill | What it solves | Platform | Needs | Touches |
|---|---|---|---|---|
| [tracker-page](skills/tracker-page) | Long agent runs lose their state in the chat. Claude keeps it in one file and shows it as a live page on localhost, with comments you can leave for later. | macOS, Linux | Python 3 | writes a tracker folder in your project; serves 127.0.0.1 |
| [step-by-step](skills/step-by-step) | Work that must happen in order (a migration, a rollout, a runbook). Claude proposes one step, waits for your go, runs it or hands you the command, and prints what happened and what's next. **Runs nothing that changes things without a go for that step.** | macOS, Linux | Python 3, bash; tracker-page optional | writes a run folder you choose; runs the commands you approve |
| [mac-disk-cleanup](skills/mac-disk-cleanup) | A full disk, cleaned one approved and measured step at a time. **Deletes files after you approve each step.** | **macOS only** | Python 3, [dust](https://github.com/bootandy/dust), tracker-page | writes `~/disk-cleanup-tracker/`; deletes what you approve |
| [worktree-cleanup](skills/worktree-cleanup) | Git worktrees pile up. Claude lists which ones are safe to remove and why, checked against the remote and merged PRs. **Removes only the ones you name.** | macOS, Linux | Python 3, git 2.38+, lsof; `gh`, `glab` or `bkt` optional | writes a report to `~/.local/state/worktree-cleanup/`; removes what you approve |
| [session-export](skills/session-export) | Share a Claude Code session as clean Markdown, not a terminal dump. Credential masking is best-effort. | any | Python 3 | reads your session transcripts; writes the file you name |
| [claude-usage](skills/claude-usage) | Claude checks your 5-hour and weekly plan usage before starting something expensive. **Needs a one-line status-line hook.** | macOS, Linux | bash, jq 1.6+ | writes `~/.claude/usage-cache.json` |
| [diagram-style](skills/diagram-style) | Diagrams Claude draws look like one consistent set instead of a different sketch each time: colour by role, one font, title as the conclusion. | any | Python 3; an [Excalidraw canvas](https://github.com/yctimlin/mcp_excalidraw) or [draw.io desktop](https://www.drawio.com) (via drawio-diagrams) | writes the figures you ask for |
| [drawio-diagrams](skills/drawio-diagrams) | Editable draw.io diagrams with no canvas server: Claude writes a short script, exports a PNG with the draw.io CLI and checks it. A script reports what draw.io doesn't: missing cards or arrows, unknown icons, arrows through cards. Official AWS and GCP icons, AWS's own subnet colours, the diagram-style look. | macOS, Linux | Python 3, [draw.io desktop](https://www.drawio.com) (or Docker), diagram-style | writes the figures you ask for |
| [md-toc](skills/md-toc) | Long Markdown documents get a TL;DR, a summary and a table of contents whose links work, on GitHub and in viewers that don't make heading ids (mdserve). Every in-page link is checked. | any | Python 3; `gh` for the optional GitHub check | rewrites the Markdown file you point it at |
| [docs-sweep](skills/docs-sweep) | Before a change becomes a PR, Claude sweeps the whole repo's docs for everything the change made stale, not only the lines the diff touched. A script finds removed values still mentioned, paths that no longer exist, broken links, and counts or versions in prose that disagree with the repo. | any | Python 3, git | nothing by itself; Claude edits the docs it finds stale |
| [prove-it](skills/prove-it) | Claude uses a change the way a user would, with and without it, and reports each claim as proven, failed or not proven. A script refuses "proven" when both sides gave the same answer. Terraform is planned, never applied. **Runs only when you invoke it.** | any | Python 3, git; the tools your change uses, e.g. Terraform, or Helm, kind and Docker | writes a report inside the git folder; starts and removes a local `kind` cluster |
| [pre-pr-review](skills/pre-pr-review) | Before a change request goes to a shared repo, you review its description and every changed file together in crit, and Claude revises until you approve. **Runs only when you invoke it.** | any | Python 3, git, [crit](https://crit.md) | writes a draft to `.git/pre-pr-review/`; crit serves 127.0.0.1 |
| [confluence-comment](skills/confluence-comment) | Comments on someone's Confluence page notify people as soon as they're posted. Claude drafts each one as a Markdown file, you review them one at a time in crit, then you post each approved one yourself with one command and Claude checks that it arrived as written. **Claude never posts.** | any | Python 3, [crit](https://crit.md), an Atlassian API token per site | calls your Confluence sites' REST API (`post` creates a comment, the rest only read); writes the posted id into each comment file |
| [browser-select](skills/browser-select) | With several browsers connected to Claude in Chrome, Claude asks which one instead of acting in the wrong account. | any | [Claude in Chrome](https://claude.com/chrome) in 2+ browsers, Python 3 | writes `~/.claude/browsers.json` |
| [whats-up](skills/whats-up) | You come back to a long session and have lost the thread. Claude answers what it's about, where it stands, what's next and what it needs from you, checked against git rather than memory. | any | git; `gh` optional | nothing (read-only) |
| [wrap-up](skills/wrap-up) | A clean stop before `/exit`: uncommitted and unpushed work settled with you, checks run, loose ends and next steps listed, a summary left in the chat. **Discards only after you type `discard`.** | any | git; `gh` optional | commits you approve; nothing pushed unasked |
| [agy-delegate](skills/agy-delegate) | Claude hands a self-contained task to a Gemini agent through Google's Antigravity CLI, then checks the diff itself. A script catches runs that report success but did nothing. **`agy` runs without permission prompts.** | macOS | bash, jq, git, [agy](https://antigravity.google/docs/cli/install) | `agy` edits files in a separate git worktree and runs commands; sends what it reads to Google |
| [watch-script](skills/watch-script) | You want to watch a rollout, a pipeline or a server yourself. Claude writes one read-only script that runs all the commands and redraws them on one screen, tests it, and gives you one line to run. | macOS, Linux | bash, Python 3 | writes the script; runs its read-only checks once |

None of them use the network themselves, except drawio-diagrams, which pulls a Docker image when draw.io desktop isn't installed; md-toc's opt-in `--github` check, which sends the file to GitHub's Markdown API; whats-up and wrap-up, which ask `gh` about the branch's PR when `gh` is installed; worktree-cleanup, which asks each repo's remote for its branches and `gh`, `glab` or `bkt` for its PRs; step-by-step, which runs the commands you approve; prove-it, whose Terraform plans and Helm installs reach whatever your code points at; confluence-comment, which calls the REST API of the Confluence sites you configure; agy-delegate, which runs `agy`, and that sends the brief and the files it reads to Google; and watch-script, whose scripts run the commands you asked for, such as `kubectl` or `gh`.

## Install (30 seconds)

```bash
npx skills add stv-io/claude-skills
```

It asks which skills and which agents to install for. Without `-g` they go into the current project (`.claude/skills/`); with `-g` into `~/.claude/skills/` for every project. To install one directly:

```bash
npx skills add stv-io/claude-skills --skill session-export -g
```

Three skills need a minute of setup after installing: [claude-usage](skills/claude-usage#set-up-the-status-line-hook-once) (a status-line hook), [browser-select](skills/browser-select#set-up-name-your-browsers-once) (name your browsers) and [confluence-comment](skills/confluence-comment#set-up-a-site) (a token per Confluence site). Each skill's README lists what it needs, with install and check commands.

## Update or remove

```bash
npx skills update -g                        # all skills installed with -g
npx skills remove session-export -g         # one skill
```

## What they do

### tracker-page

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/tracker-page-dark.png">
  <img alt="A live status page with a progress bar, blocked and decision panels, phases of items with statuses, and a recent-activity timeline." src="assets/tracker-page.png">
</picture>

A live local page for a long task, driven by one `status.json` that Claude updates after every step: phases, statuses, blockers, decisions for you, links, an activity log. Leave comments on any item and press **Send to Claude**. It also builds side-by-side review pages (before/after, Approve/Hold) for approving content in batches. [Read more →](skills/tracker-page)

### step-by-step

For a sequence that must go in order with a person saying "go" between steps. Each step is proposed with what it changes, how to undo it and how it will be checked, and nothing runs until you approve that step. Claude runs it or hands you a `! command` line and reads the output; a failed step or check stops the run until you choose retry, fix or skip. The state lives in a folder, so a run survives a new session, and `--tracker` shows it as a live tracker-page. [Read more →](skills/step-by-step)

### mac-disk-cleanup

<img alt="mac-disk-cleanup: baseline, propose, you approve, then a guarded and measured step, logged in a tracker page." src="assets/diagrams/mac-disk-cleanup.png">

Measures first, proposes candidates biggest-first by risk tier, and asks before every step (personal files always one at a time). Each step's real gain is measured with `df` and logged in a tracker page. It knows the usual developer hotspots and their own clean commands, and it refuses to delete symlinks, anything outside your home folder, or top-level folders like `~/Documents`. [Read more →](skills/mac-disk-cleanup)

### worktree-cleanup

Finds every linked worktree under your code folder and sorts them: gone, safe, needs a look, keep. "Safe" means clean, idle, no process inside, no ignored file that exists only there, and every commit merged (squash merges included) or on the remote right now. Removal checks each one again, never forces, keeps the branch and logs the command that brings it back. [Read more →](skills/worktree-cleanup)

### session-export

<img alt="session-export: prompts, answers and one line per tool call go into the Markdown; thinking and tool output are left out; known secrets are masked." src="assets/diagrams/session-export.png">

Numbered prompts, Claude's original answers, one line per tool call, a contents list and outcomes, for the whole session or a range of prompts. Home paths and common token formats are masked. Read the file before you share it. [Read more →](skills/session-export)

### claude-usage

<img alt="claude-usage: your status line feeds a cache that Claude reads before big runs." src="assets/diagrams/claude-usage.png">

Your status line saves the plan's rate limits to a cache; the skill reads it, so Claude can tell you "5h: 44%, resets 15:10" and ask before launching a big fan-out when you're close to a limit. [Read more →](skills/claude-usage)

### diagram-style

<img alt="diagram-style reference figure: colour by role, one font, a legend and a title that states the conclusion." src="skills/diagram-style/reference.png">

One house style for architecture diagrams, in Excalidraw or draw.io: colour by role (open-color palette), Helvetica sizes, zone, card, chip and arrow rules, a title that states the conclusion, and a checklist before a figure is done. Every value is in `tokens.json`; `reference.py` draws a figure from them. The diagrams in this repo are drawn with it. [Read more →](skills/diagram-style)

### drawio-diagrams

<img alt="AWS 3-tier web app in draw.io: official AWS group shapes, house-style cards and role-coloured arrows." src="skills/diagram-style/ports/drawio/examples/aws-3tier.png">

The same house style in draw.io, without the Excalidraw canvas server or an MCP. A Python script writes the `.drawio` (uncompressed XML, diffs in Git), the draw.io CLI exports it, a script checks that everything was drawn and no arrow runs through a card, and Claude checks the PNG. AWS uses draw.io's built-in icons and AWS's own subnet colours; GCP embeds the official icons. [Read more →](skills/drawio-diagrams)

### browser-select

<img alt="browser-select: Claude asks which browser, gets its deviceId from the browsers CLI, and selects it in Claude in Chrome." src="assets/diagrams/browser-select.png">

Gives each connected browser a name you choose (`work-chrome`, `personal-dia`), makes Claude ask which one to use when you haven't said, and keeps your answer for the session. [Read more →](skills/browser-select)

### whats-up

A longer, checked answer than the built-in one-line `/recap`. **Need from you** first, then what the session is about, its status (done with evidence, in progress, stuck or dropped), and the next step. Where the conversation and the repo disagree, it says so. It's read-only. [Read more →](skills/whats-up)

### wrap-up

Lists uncommitted and unpushed work, background jobs and new TODOs. It runs the repo's checks, then asks for each change: commit, WIP commit, leave or discard. It offers pushes, lessons and next steps but never does them unasked, and ends with a summary block and a verdict on whether `/exit` is safe. It writes no handoff file. [Read more →](skills/wrap-up)

### md-toc

Claude writes a one-line TL;DR and a short summary. A script builds the table of contents from the headings, writes the matching anchor into each heading so links work even where the viewer makes no heading ids, and checks every `#link` in the file with `file:line` for each broken one. Tests run the output through mdserve, Python-Markdown and GitHub's renderer. [Read more →](skills/md-toc)

### docs-sweep

Before a branch becomes a PR, Claude lists what the change changed (names, numbers, behaviour, what exists, what is built) and sweeps the whole repo for docs it made untrue: README status lines, layout trees, counts in prose, "not built yet" lists, comments elsewhere that say "keep in step with". A script finds removed values the repo still mentions, Markdown paths that don't exist, broken links, and counts or versions in prose that disagree with the repo (`seven skills` when there are eight, `Terraform 1.9` when it pins 1.12); Claude judges each hit, fixes the stale ones with the smallest edit, leaves history pages alone and reports what it found that the change didn't cause. [Read more →](skills/docs-sweep)

### prove-it

You run `/prove-it` on a branch. Claude writes down what the change claims, runs the same check on the base branch and on the change, tries to break it, and reports the evidence, including what it couldn't check. `bin/prove-it` keeps the rules: it sets up the base worktree, refuses "proven" when both sides gave the same answer or there's no saved evidence, compares Terraform plans without writing their JSON to disk, and gives `kind` a kubeconfig of its own so it never touches your real clusters. [Read more →](skills/prove-it)

### pre-pr-review

You run `/pre-pr-review` before opening a PR or MR. Claude drafts the description from the repo's template and opens one crit session: the description first, then each changed file as a diff against the base, uncommitted edits included. You comment, Claude edits the text or the code and replies in crit, round after round, until you finish one with no comments. Then you get the exact `gh`, `glab` or `bkt` command with the approved text as the body. Claude never starts it on its own, so personal repos are untouched. [Read more →](skills/pre-pr-review)

### confluence-comment

One Markdown file per comment, with a few lines on top saying where it goes: an inline comment anchored on page text, a reply, or a page-level comment, on any Atlassian Cloud site you've configured. A dry run checks every file first: the page and parent exist, the anchor occurs exactly once, the Markdown converts. You review the files one at a time in crit, Claude revises until you approve, and you post each one with `! confluence-comment post <file>`. The file then records the comment's id and link, so it can't be posted twice, and `verify` reads every comment back from Confluence. A deny rule in your settings can make sure Claude never runs `post` itself. [Read more →](skills/confluence-comment)

### agy-delegate

Claude writes a brief, runs `agy` headless in the background, then reads the diff and reruns the tests before reporting. Edits only run in a separate git worktree, research runs are flagged if they change files, and denied actions, timeouts and empty answers are reported as problems even when `agy` says `SUCCESS`. It skips `agy`'s permission prompts, so use it where you'd trust an agent. [Read more →](skills/agy-delegate)

### watch-script

Instead of ten commands in ten terminals, one script: every check runs in parallel with its own timeout, narrow sections sit side by side so it all fits the window, and anything cut says so. An expired login shows as `FAILED` with its message, not as an empty section. The header names the cluster, account or host, in red if it's the wrong one. Any command works, not only `kubectl`. [Read more →](skills/watch-script)

## Hacking on these

To edit the skills and have changes take effect immediately, clone the repo and symlink the folders instead of installing copies:

```bash
git clone https://github.com/stv-io/claude-skills.git ~/code/claude-skills
for s in tracker-page step-by-step browser-select claude-usage session-export mac-disk-cleanup worktree-cleanup diagram-style drawio-diagrams md-toc docs-sweep prove-it pre-pr-review confluence-comment whats-up wrap-up agy-delegate watch-script; do
  ln -s ~/code/claude-skills/skills/$s ~/.claude/skills/$s
done
# Optional: put the CLIs on your PATH
ln -s ~/code/claude-skills/skills/browser-select/bin/browsers           ~/.local/bin/browsers
ln -s ~/code/claude-skills/skills/claude-usage/bin/claude-usage         ~/.local/bin/claude-usage
ln -s ~/code/claude-skills/skills/claude-usage/bin/claude-usage-capture ~/.local/bin/claude-usage-capture
ln -s ~/code/claude-skills/skills/session-export/bin/session-export     ~/.local/bin/session-export
ln -s ~/code/claude-skills/skills/worktree-cleanup/bin/worktree-cleanup ~/.local/bin/worktree-cleanup
ln -s ~/code/claude-skills/skills/md-toc/bin/md-toc                     ~/.local/bin/md-toc
ln -s ~/code/claude-skills/skills/docs-sweep/bin/docs-sweep             ~/.local/bin/docs-sweep
ln -s ~/code/claude-skills/skills/prove-it/bin/prove-it                 ~/.local/bin/prove-it
ln -s ~/code/claude-skills/skills/pre-pr-review/bin/pre-pr-review     ~/.local/bin/pre-pr-review
ln -s ~/code/claude-skills/skills/confluence-comment/bin/confluence-comment ~/.local/bin/confluence-comment
ln -s ~/code/claude-skills/skills/agy-delegate/bin/agy-delegate ~/.local/bin/agy-delegate
```

Don't run `npx skills add` over these symlinks: it replaces them with copies without asking.

tracker-page, step-by-step, worktree-cleanup, diagram-style's draw.io port, md-toc, docs-sweep, prove-it, pre-pr-review, confluence-comment and watch-script have tests (`uv` is all you need); see [tracker-page's SKILL.md](skills/tracker-page/SKILL.md#changing-the-scripts), [worktree-cleanup's README](skills/worktree-cleanup/README.md#tests), [step-by-step's README](skills/step-by-step/README.md#tests), [the draw.io port's README](skills/diagram-style/ports/drawio/README.md), [md-toc's README](skills/md-toc/README.md#tests), [docs-sweep's README](skills/docs-sweep/README.md#tests), [prove-it's README](skills/prove-it/README.md#tests), [pre-pr-review's README](skills/pre-pr-review/README.md#tests), [confluence-comment's README](skills/confluence-comment/README.md#tests) and [watch-script's README](skills/watch-script/README.md#tests).

## License

[MIT](LICENSE)
