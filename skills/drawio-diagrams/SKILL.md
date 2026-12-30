---
name: drawio-diagrams
description: Draw architecture and infrastructure diagrams as draw.io (.drawio) files, generated from a short Python script, exported to PNG/SVG with the draw.io desktop CLI and checked by eye. No canvas server, no MCP. Use when the user wants a diagram in draw.io, an editable .drawio file, AWS or GCP architecture diagrams with official icons in draw.io, or asks to "draw this like the Excalidraw ones but in draw.io". Composes with diagram-style (house look, via its ports/drawio builder); provider conventions (AWS VPC and subnet colours, GCP boundaries) win over house roles for their own boundaries.
---

# draw.io diagrams

A diagram is three files side by side: **the generator script** (the source), the `.drawio` it writes
(editable in draw.io), and the `.png`/`.svg` export (what goes in a doc). Nothing runs in the
background: Claude writes the script, runs it, exports, looks at the PNG, adjusts, repeats.

## Needs

- draw.io desktop: `brew install --cask drawio` (gives the `drawio` CLI). Without it, `render.sh`
  falls back to the `rlespinasse/drawio-desktop-headless` Docker image (fonts become Liberation Sans).
- Python 3, standard library only.
- GCP icons only: the official Google Cloud icon set as `svg/<slug>.svg`, downloaded from
  [Google's icon page](https://cloud.google.com/icons). Found through `GCP_ICONS_DIR` (the folder
  that holds `svg/`), or else the checkout behind the `gcp-diagrams` skill, if you have it.
  AWS icons are built into draw.io.

Paths below: `PORT=~/.claude/skills/diagram-style/ports/drawio`, `HERE=` this skill's folder.

## Workflow

1. **Read the style first.** `diagram-style`'s `STYLE.md` for the rules, then
   `$PORT/house-style-drawio.md` for how they map to draw.io (card idiom, style strings, AWS groups).
2. **Write a generator script** next to where the figure will live, named for the figure
   (`<name>.py` writes `<name>.drawio`). Start from the closest example and keep its shape:
   - `$PORT/examples/aws-3tier.py`: AWS, VPC/AZ/subnet nesting, ~120 lines for 18 services
   - `$PORT/examples/gcp-ncc.py`: GCP, cloud > project > region > VPC, official GCP icons
   - `$PORT/examples/reference.py`: house roles without a provider
   Use `drawio_house.Diagram` (`sys.path.insert(0, PORT)`). Coordinates are absolute page px; the
   builder converts to draw.io's parent-relative geometry, so nesting never changes the maths.
3. **Run and export:** `python3 <name>.py && $PORT/render.sh <name>` writes `<name>.png` (scale 2)
   and `<name>.svg` (40px border), then checks the SVG with `check_render.py`. Fix every line it prints
   before looking at the picture:
   - `E-…` (exit 1): something isn't drawn: a duplicate id, an arrow to a missing card, an icon name
     draw.io doesn't know, or an old SVG.
   - `W-THROUGH-CARD`, `W-KINK`: an arrow runs through a card, or has a small step where it should be
     straight. If one is intended, say so when you hand over.
   The builder itself stops with a `ValueError` on a duplicate id or an arrow to a missing card.
4. **Look at the PNG** (Read it): the check knows nothing about text or meaning. Check: labels clear of borders and icons, arrows not crossing text,
   title states the conclusion,
   legend lists only what's used. Fix coordinates in the script, re-run.
   **Stop after 2 rounds of fixes on your own**: show the PNG and list what is still wrong, rather than
   keep nudging. Rounds the user asks for don't count.
5. **Hand over:** give the user the PNG and `open -a draw.io <name>.drawio` for editing.
   Commit all four files (`.py`, `.drawio`, `.png`, `.svg`).

**The script is the source.** Re-running it overwrites the `.drawio`. If the user edits the
`.drawio` in the app, either port the edit back into the script, or declare the `.drawio` the source
from then on (say which in the commit) and edit its XML directly, with style strings from the addendum.

## Icons and shapes

- **AWS:** draw.io's built-in `mxgraph.aws4.*`. In a card: `icon=("ec2", "compute")` (name, AWS
  category for the official fill colour). Find names with `$HERE/scripts/find_shape.py --lib aws4 <word>`,
  which reads them from the installed app, so they match the renderer. Never guess a name: an unknown
  shape exports as an empty box with no error from draw.io (`check_render.py` reports it as `E-EMPTY-ICON`).
- **GCP:** `icon=("google-kubernetes-engine", "gcp")` embeds the official SVG as a data URI. Slugs are the
  icon set's file names (`ls $GCP_ICONS_DIR/svg`, or `gcp-diagrams`' `excalidraw/icon_payload.py --provider gcp --search`).
  draw.io's own GCP shapes are the 2019 `gcp2` set plus ~45 `gcp3` category icons: no Cloud NAT, NCC or
  Artifact Registry, so don't use them for products.
- **Anything else** (Kubernetes, vendors, brand marks): `icon=("path/to/icon.svg", "svg")`.

## Provider conventions (they override house roles for their own boundaries)

All colours below come from `diagram-style`'s `tokens.json` `provider` block, which the Excalidraw
skills (`aws-diagrams`, `gcp-diagrams`) use too, so a figure looks the same in either tool. Change
them there, never in a script.

**AWS** (`d.aws_zone(id, kind, ...)`): official `mxgraph.aws4.group` shapes and corner icons.
VPC `#8C4FFF` purple, **public subnet `#7AA116` green, private subnet `#00A4A6` teal-blue** (AWS's own
colours, so AWS readers read them right). Nesting: Cloud > Region (decoration only, `container=0`) >
VPC > AZ (dashed plain box) > subnet. Auto Scaling group: dashed grouping across the AZs.
Legend: `("swatch", "aws_public", "Public subnet")`, `("swatch", "aws_private", "Private subnet")`.

**GCP** (`d.gcp_zone(id, kind, ...)`), carried over from the `gcp-diagrams` Excalidraw conventions:

| kind | stroke | fill | title | line | icon |
|---|---|---|---|---|---|
| `cloud` | `#4dabf7` 2px | `#f5f8fa` | `#1971c2` | solid | none (the logo is a wordmark) |
| `org` / `folder` | `#1e1e1e` | white | ink | solid | hierarchy glyph |
| `project` | `#1971c2` | white | `#1971c2` | solid | `project` |
| `vpc` | `#1971c2` | white | `#1971c2` | dashed | `virtual-private-cloud` |
| `region` | `#ffd8a8` | `#fff4e6` | `#e8590c` | solid | none |
| `zone` | `#ffa94d` | none | `#e8590c` | dashed | none |

Nesting: Google Cloud > (org > folder >) project > region > VPC > zone. Services inside are house
cards with the official icon; card colour and arrow colour follow house roles (`owned`, `hub`, ...).
Hierarchy diagrams (org/folder/project trees): right-angle connectors with no arrowheads, as in
`gcp-diagrams`.

## Projects that already generate figures from code

If a repo already has its own layout modules and renderers (one layout, several backends), add a
draw.io **backend** there instead of rewriting figures: implement the repo's primitives (rect, text,
icon, arrow, line) as draw.io cells, keep the repo's palette, and export with `drawio -x`. The
layouts stay the single source and the `.drawio` becomes one more output.

## draw.io gotchas

- Inline images: `image=data:image/svg+xml,<base64>` **without** `;base64` (`;` separates style keys).
- Text placed from an SVG baseline: lift the box by ~0.95 × font size; `spacing=0;verticalAlign=top`.
- `arcSize` is a percentage unless `absoluteArcSize=1`; then the corner radius is `arcSize / 2` px.
- Export crops to the content. For a fixed page size, add a page-sized white rect first (locked).
- Keep the XML uncompressed (`<mxfile><diagram><mxGraphModel>`) so it diffs in Git.
- The desktop CLI prints harmless `task_policy_set` / GPU warnings on macOS.
