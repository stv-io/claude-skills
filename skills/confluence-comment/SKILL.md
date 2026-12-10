---
name: confluence-comment
description: Draft Confluence page comments as Markdown files, review them with the user in crit one file at a time, and hand over the exact command for the user to post each one with the `confluence-comment` CLI (inline, reply or page-level, on any configured Atlassian Cloud site); then verify what went up. Use for "comment on this Confluence page", "draft replies to the comments on …", "review the comments in crit and post them", "reply to X's comment on the wiki", "verify the comments went up", or any review of a Confluence page that should end as comments. Claude drafts, checks and verifies; only the user runs `post`.
---

# confluence-comment

Comments on someone else's page are outward-facing: once posted, people get notified. So the text is
reviewed first, as files, in [crit](https://crit.md), and **the user posts each comment themselves**.

**Never run `confluence-comment post`.** Not after the user approves the text in crit, and not when asked to
"post it for me". Approval of the wording is not a go-ahead to send. Give the user the exact command to run
(in Claude Code, with the `!` prefix). Everything else (`list`, `check`, `status`, `verify`) is read-only:
run it freely. A permission rule can enforce this; see the README.

The CLI is `bin/confluence-comment` in this skill's folder (Python 3.9+, standard library only).
`confluence-comment --help` has the full file format and config.

```bash
confluence-comment list   <page-url>        # existing comments: ids, anchors, replies
confluence-comment check  <file|dir>...     # dry run: targets, anchors, parents, storage XHTML
confluence-comment status <file|dir>...     # pending / posted / skipped
confluence-comment verify <file|dir>...     # read posted comments back, compare with the files
confluence-comment post   <file>            # the user only
```

## 1. Set up

Put the files in a folder that belongs to the work (a notes folder in the project), not a temp folder: the
files record what was posted and where.

```bash
confluence-comment list 'https://<site>.atlassian.net/wiki/spaces/<KEY>/pages/<id>/<title>'
```

Use it to find parent ids for replies, and to see what is already on the page. Read the page itself too
(an Atlassian MCP server or the REST API), so comments quote it accurately.

If the site is not in `~/.config/confluence-comment/sites.json`, stop and ask the user to set it up (see
Config below). Never ask for, read or handle the token.

## 2. One file per comment

Name them `NN-<type>-<slug>.md` so they sort in posting order. Prefer URLs to bare ids: a URL carries the site.

```markdown
---
type: inline                      # inline | reply | footer
page: https://<site>.atlassian.net/wiki/spaces/<KEY>/pages/<id>/<title>
selection: The exact sentence on the page to anchor on.
---
Comment body in Markdown.
```

```markdown
---
type: reply
parent: https://<site>.atlassian.net/wiki/spaces/<KEY>/pages/<id>/<title>?focusedCommentId=<comment id>
---
Reply body.
```

Anchors:

- `selection` must be **unique** on the page. A single common word can match a dozen times; `check` refuses
  it unless you lengthen it or set `match_index` (0-based). Prefer a whole clause.
- Prefer plain text. A selection that spans inline code or a link may pass `check` and still be rejected
  by Confluence on `post`.
- Replies go to the **top-level** comment: Confluence has no reply to a reply. `check` names the right parent.
- Comments the user already left on the page are context: say how new ones relate, don't repeat them.

```bash
confluence-comment check comments/
```

Fix every failure before the user reviews the text.

## 3. Review in crit, one file at a time

Use the crit skill for the review loop. For each file:

1. Open it in crit (in the background, with a long timeout), and give the user the localhost URL.
2. Apply the user's comments to the file, reply in crit, start the next round.
3. When the user approves, give them the post command with the absolute path, then open the next file:

   ```
   ! confluence-comment post /absolute/path/comments/NN-….md
   ```

- "Skip this" or "don't post" on a file: add `skipped: <date>, <reason>` to its front matter; the CLI then
  refuses to post it. If the scope of the note is unclear (a line or the whole comment), say in the crit reply
  which reading you took.
- When an edit to one file makes an already-approved file inconsistent, say so before the user posts.
- When the review is over, stop the crit daemons (`crit stop --all`); stale ones can break the next launch.

## 4. After the user posts

`post` writes `posted_id`, `posted_url` and `posted_at` into the file and refuses to post it twice. Then:

```bash
confluence-comment status comments/
confluence-comment verify comments/
confluence-comment list '<page-url>'      # catches comments others (or the user, in the UI) added meanwhile
```

Report from `verify`, with a link per comment, not from the CLI's own "Posted" line.

## Config

`~/.config/confluence-comment/sites.json` (or `$CONFLUENCE_COMMENT_CONFIG`) maps each site to where its
credentials are. It holds no secrets itself.

```json
{
  "default_site": "example.atlassian.net",
  "sites": {
    "example.atlassian.net": {"env_file": "~/.config/example/credentials",
                              "user_var": "CONFLUENCE_USERNAME", "token_var": "CONFLUENCE_API_TOKEN"},
    "other.atlassian.net":   {"user": "me@example.com", "keychain_service": "confluence-other"}
  }
}
```

- `env_file`: a `KEY=value` file (`export` allowed). `keychain_service`: a macOS Keychain item the user
  created with `security add-generic-password -s <service> -a <email> -w` (it prompts for the token).
- `default_site`: for bare ids in files without `site:`.
- Never print a credentials file. If you must look, list its key names only.

## Converter

Paragraphs, `#` headings, `` `code` ``, `**bold**`, `*em*`, `[links](url)`, flat `-`/`*` and `1.` lists,
`>` quotes, fenced code (sent as `<pre>`). No tables, nested lists or images: keep comments short.
