---
name: diagram-style
description: House style for architecture and infrastructure diagrams — colour by role (open-color palette), Helvetica type scale, zone/card/chip/arrow rules, title-as-conclusion, legend, takeaway and provenance lines. Use BEFORE drawing or restyling any diagram, in Excalidraw, in draw.io or as generated SVG/PNG figures, or when the user asks for diagrams that "look like the others", a consistent diagram style, or a style guide. Composes with excalidraw-skill (canvas mechanics), drawio-diagrams (draw.io files, via ports/drawio) and aws-diagrams / gcp-diagrams (provider icons); provider boundary colours (AWS VPC/subnets, GCP cloud/project/region) come from tokens.json provider and override house roles for those boundaries.
---

# Diagram style

One style, two tools. Pick the tool first:

| Use | When |
|---|---|
| **Excalidraw** (`excalidraw-skill`, `aws-diagrams`, `gcp-diagrams`; canvas on :3030) | Sketching live with the user, iterating on a canvas they watch, hand-drawn look wanted later, quick one-offs |
| **draw.io** (`drawio-diagrams`, builder in `ports/drawio`) | A diagram that will be edited by others or kept for years, customer deliverables, AWS figures with official group shapes, anything that must diff cleanly in Git. No server needed |
| **Both** | Repos that generate figures from layout code: add a backend per tool and commit both outputs |

If the user doesn't say, ask once which tool; default to draw.io for deliverables and Excalidraw
for live sketching.

Read [`STYLE.md`](STYLE.md) before drawing. Take values from
[`tokens.json`](tokens.json) rather than retyping hex codes.

The short version:

1. **Title = the conclusion**, size 28. Subtitle 16 in secondary. Legend of only
   the roles and line styles used. Optional one-line takeaway; a provenance
   line ("Verified <date>: <how>") for anything showing live infrastructure.
2. **Colour by role, not vendor:** `managed` blue, `owned` green, `focus` orange
   (one or two per figure), `hub` cyan, `external` pink, `automation` violet,
   `risk` red, `outside` grey, `later` grey dashed. Three or four roles per figure.
3. **Helvetica (`fontFamily: 2`) everywhere, nothing below 13.** No bold:
   Excalidraw can't do it, so draw.io figures don't use it either. Use size and colour.
4. **Flat shapes:** `roughness: 0`, solid fills, rounded corners, stroke 1 for
   cards and 2 for zones and the focus card. Zone titles are separate text at the
   top-left, never a bound label.
5. **Square-cornered arrows**, filled triangle heads, coloured by the source's
   role; solid = now, dashed = later/optional/legacy, dotted = weak.
6. **Official provider icons** (via the aws-diagrams / gcp-diagrams skills if you have them; separate, not in this repo); every icon has text.
   Provider boundaries (AWS VPC and subnets, GCP cloud, project, region, zone) take the
   provider's colours from `tokens.json` `provider`, the same in both tools.
7. **Look at the rendered PNG** before you call it done.

## Reference figure

![Reference figure](reference.png)

`scripts/reference.py` draws one figure that uses every role, line style and
text size, straight from `tokens.json`. Use it to check the style renders as
intended, or as a starting point for a new figure.

```bash
python3 scripts/reference.py --out reference.excalidraw          # write the file
python3 scripts/reference.py --post                              # add to the live canvas (does not clear it)
python3 scripts/reference.py --post --dy 1200                    # stack below existing work
```

The canvas URL defaults to `http://127.0.0.1:3030`; override with `--canvas` (the canvas server's own default is port 3000).
Render a PNG with the Excalidraw MCP `export_to_image` tool.

## draw.io

`ports/drawio/` carries the same style to draw.io, generated from the same `tokens.json`: `tokens_to_drawio.py` turns `tokens.json` into
draw.io style strings and `drawio_house.py` builds figures from them. Use it through the
`drawio-diagrams` skill. Its examples render the reference figure, an AWS and a GCP architecture.

**After changing `tokens.json`,** regenerate both sides: `scripts/reference.py --out reference.excalidraw`
(and re-render `reference.png`), then `python3 ports/drawio/tokens_to_drawio.py` and re-run
`ports/drawio/examples/*.py` with `ports/drawio/render.sh`.
