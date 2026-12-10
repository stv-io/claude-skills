# confluence-comment

Comments on someone else's Confluence page notify people the moment they are posted. This skill puts a
review step in front of that: Claude drafts each comment as a Markdown file, you review the files one at a
time in [crit](https://crit.md), and you post each approved one yourself with one command. Claude then reads
the comments back from Confluence to check they arrived as written.

It handles inline comments (anchored on page text), replies, and page-level comments, on any Atlassian Cloud
site you configure, each with its own credentials.

- **Needs:** Python 3.9 or later (standard library only), [crit](https://crit.md) for the review loop,
  an Atlassian API token per site.
- **Touches:** calls the Confluence Cloud REST API of the sites you configure. `post` creates a comment;
  every other command only reads. Writes `posted_id`, `posted_url` and `posted_at` into a comment file after
  posting it. Reads `~/.config/confluence-comment/sites.json`.

```bash
bin/confluence-comment list   <page-url>     # existing comments: ids, anchors, replies
bin/confluence-comment check  <file|dir>...  # dry run: resolve targets, validate anchors and parents
bin/confluence-comment status <file|dir>...  # pending / posted / skipped
bin/confluence-comment post   <file>         # create the comment (you run this, not Claude)
bin/confluence-comment verify <file|dir>...  # read posted comments back and compare
```

## A comment file

```markdown
---
type: inline                      # inline | reply | footer
page: https://example.atlassian.net/wiki/spaces/DOC/pages/123456/Some+Title
selection: The exact sentence on the page to anchor on.
---
Comment body in **Markdown**.
```

A reply uses `parent: <comment URL with ?focusedCommentId=…>` instead of `page` and `selection`. Add
`skipped: <reason>` to keep a file from ever being posted. `bin/confluence-comment --help` has the full format.

## Set up a site

1. Create an API token for your Atlassian account (Account settings → Security → API tokens).
2. Store it, either in the macOS Keychain:

   ```bash
   security add-generic-password -s confluence-example -a you@example.com -w   # prompts for the token
   ```

   or in a `KEY=value` file only you can read.
3. Describe the site in `~/.config/confluence-comment/sites.json`:

   ```json
   {
     "sites": {
       "example.atlassian.net": {"user": "you@example.com", "keychain_service": "confluence-example"}
     }
   }
   ```

   For a file: `{"env_file": "~/.config/example/credentials", "user_var": "CONFLUENCE_USERNAME",
   "token_var": "CONFLUENCE_API_TOKEN"}`. Optional top-level key: `default_site` (for bare ids).
4. Check it: `bin/confluence-comment list <a page URL on that site>`.

## Keep Claude from posting

The skill tells Claude never to run `post`. To enforce it, deny the command in `~/.claude/settings.json`:

```json
{ "permissions": { "deny": ["Bash(confluence-comment post*)", "Bash(*confluence-comment post*)"] } }
```

Commands you run yourself with Claude Code's `!` prefix are not subject to permission rules, so you can
still post.

## Limits

- An inline anchor must be text that appears on the page. A common word matches many times: `check` refuses
  it unless you lengthen it or give `match_index`. Anchors that span inline code or links may be rejected by
  Confluence even when `check` passes.
- Confluence has no reply to a reply; replies go to the top-level comment.
- The Markdown converter is small: paragraphs, headings, inline code, bold, italics, links, flat lists,
  quotes and fenced code. No tables, nested lists or images.
- Atlassian Cloud only (REST API v2). Not Confluence Data Center.

## Tests

```bash
cd skills/confluence-comment/tests
uv run --no-project --with pytest pytest -q
```

They run offline: the Markdown converter, URL parsing, front matter, and the refusal to post a file twice
or a skipped one.
