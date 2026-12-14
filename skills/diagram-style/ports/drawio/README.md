# diagram-style for draw.io

The house style as draw.io style strings, generated from `../../tokens.json`, plus a small builder.
The [drawio-diagrams](../../../drawio-diagrams) skill says how Claude uses it.

| File | What it is |
|---|---|
| `tokens_to_drawio.py` | **The generator.** Reads `tokens.json` and builds every draw.io style string (text, zones, AWS groups, cards, chips, swatches, arrows per role and line style, icons). Writes `house-style-drawio.md` and `house-style.xml` |
| `house-style-drawio.md` | **The addendum:** the card idiom, AWS group colours, and a paste-ready style string per element. Generated, do not hand-edit |
| `house-style.xml` | draw.io custom library (File > Open Library from > Device): zones, cards, chips and arrows for every role, AWS groups |
| `drawio_house.py` | The builder (`Diagram`): absolute coordinates in, nested draw.io XML out. Zones, AWS groups (`aws_zone`), GCP boundaries (`gcp_zone`), cards with an AWS, GCP or any SVG icon, chips, legend, edges with labels, title, subtitle, takeaway, provenance |
| `render.sh` | `./render.sh examples/aws-3tier` exports PNG (scale 2) and SVG (40px border) with the draw.io CLI, or Docker if it isn't installed |
| `examples/` | `aws-3tier.py`, `gcp-ncc.py`, `reference.py` and the `.drawio` and `.png` each writes |

When `tokens.json` changes: `python3 tokens_to_drawio.py`, then re-run the example scripts and `render.sh`.

## Decisions worth knowing

- **Provider boundaries keep the provider's colours.** AWS VPC `#8C4FFF`, public subnet `#7AA116`, private subnet `#00A4A6`; GCP boundaries follow the `gcp-diagrams` convention (see the drawio-diagrams skill). Cards and arrows inside them use house roles.
- **Card = draw.io `group` + rect + 32px icon,** so card and icon move as one piece in the app and a card keeps its house colour.
- **Zone titles live in a top layer** called "Zone titles", on a patch of the zone's fill, so arrows pass under them. Move a zone's title with the zone, or turn the layer off to edit underneath.
- **GCP icons are embedded SVGs,** not draw.io's `gcp2` shapes, which are the 2019 set and lack most current products.
- **Font:** `Helvetica`. draw.io desktop on a Mac renders it; the Docker exporter substitutes Liberation Sans (same metrics).
