# drawio-diagrams

**Architecture diagrams as editable draw.io files, with no canvas server and no MCP. Claude writes a short Python script, it writes the `.drawio`, the draw.io CLI exports a PNG, and Claude looks at the PNG before calling it done.**

![AWS 3-tier web app drawn with this skill: official AWS group shapes, VPC purple, public subnets green, private subnets teal, house-style cards and role-coloured arrows.](../diagram-style/ports/drawio/examples/aws-3tier.png)

*Drawn by [`examples/aws-3tier.py`](../diagram-style/ports/drawio/examples/aws-3tier.py) with the [diagram-style](../diagram-style) draw.io port.*

- **AWS:** draw.io's built-in `mxgraph.aws4` icons and group shapes, with AWS's own VPC and subnet colours. `scripts/find_shape.py` looks shape names up in the installed app, so a name is never guessed.
- **GCP:** the official Google Cloud icons embedded in the file (draw.io's own GCP shapes are the 2019 set), inside cloud, project, region, VPC and zone boundaries.
- **Checked after every export:** a script compares the SVG with the `.drawio` and reports cards or arrows that weren't drawn, icons draw.io doesn't know, and arrows that run through a card. draw.io itself reports none of these.
- **The house style** from [diagram-style](../diagram-style): colour by role, one font, the title states the conclusion.
- **Plain files:** the script is the source, and the `.drawio` is uncompressed XML that diffs in Git and opens in draw.io desktop or [app.diagrams.net](https://app.diagrams.net).

## Install

```bash
npx skills add stv-io/claude-skills --skill drawio-diagrams --skill diagram-style -g
brew install --cask drawio
```

## What you need

- **draw.io desktop** (`brew install --cask drawio`) for the `drawio` export CLI. Without it, the export falls back to the `rlespinasse/drawio-desktop-headless` Docker image.
- **Python 3** (standard library only) and the **diagram-style** skill, whose `ports/drawio` folder holds the builder.
- For GCP only: the official Google Cloud icons as SVG files, in `$GCP_ICONS_DIR/svg/<slug>.svg`: download them from [Google's icon page](https://cloud.google.com/icons), name each file after the slug you use in the script, and point `GCP_ICONS_DIR` at the folder that holds `svg/`.

## Use it

*"Draw this architecture in draw.io"*, *"make an editable diagram of the VPC"*, *"redo the Excalidraw figure in draw.io"*.

## What it touches

- **Writes** the generator script, `.drawio`, `.png` and `.svg` you ask for, and a shape-name cache in `~/.cache/drawio-shapes-*.txt`.
- **Network:** none with the draw.io CLI, which runs locally. The Docker fallback pulls its image the first time.
